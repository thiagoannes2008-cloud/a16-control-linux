// SPDX-License-Identifier: GPL-2.0-or-later
/*
 * a16_ec - control minimo y seguro del EC del GIGABYTE GAMING A16 3WH
 *
 * Usa solo los metodos ACPI-WMI que el propio firmware publica (WMBC/WMBD),
 * y de ellos solo una lista cerrada. No accede a la RAM del EC ni a la flash.
 *
 * Margenes que no se pueden saltar (los mismos que A16 Control para Windows):
 *   CPU        SPL 15-25 W, sPPT 30-80 W, fPPT 30-80 W
 *   Refuerzo   ventiladores al maximo a partir de 60-85 C
 *   Carga      60-100 %
 *
 * NO se exponen a proposito:
 *   0x68/0x67  curva propia: en este equipo el EC acepta los puntos pero no los usa,
 *              y deja los ventiladores fijos al 22 % aunque la CPU se caliente
 *   0x70       velocidad fija (en un modelo hermano paro los ventiladores)
 *   0x51 = 3/4 expulsar y recuperar la grafica (colgaria el driver de Linux)
 *   0xE6       escribir el MUX (solo se lee)
 *
 * Los identificadores salen del DSDT de este equipo y se contrastaron con
 * drivers libres para modelos hermanos (orpheus497/gigabyte-laptop-wmi, GPL).
 */
#define pr_fmt(fmt) KBUILD_MODNAME ": " fmt

#include <linux/acpi.h>
#include <linux/delay.h>
#include <linux/dmi.h>
#include <linux/hwmon.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/platform_device.h>
#include <linux/power_supply.h>
#include <linux/wmi.h>
#include <linux/workqueue.h>
#include <asm/amd/node.h>
#include <acpi/battery.h>

#define GUID_GET "ABBC0F6F-8EA1-11D1-00A0-C90629100000"
#define GUID_SET "ABBC0F75-8EA1-11D1-00A0-C90629100000"

#define M_SILENT	0x57
#define M_GAMING	0x71
#define M_CHG_MODE	0x64
#define M_CHG_LIMIT	0x65
#define M_TEMP_CPU	0xE1
#define M_TEMP_SYS	0xE2
#define M_RPM1		0xE4
#define M_RPM2		0xE5
#define M_POWER		0xED	/* solo escritura en este firmware */
#define M_FIXED		0x6A
#define M_STEP		0x67
#define M_DUTY1		0x6B
#define M_DUTY2		0x47
#define M_RDUTY1	0x46
#define M_RDUTY2	0x47
#define M_NVPOWER	0x51
#define M_MUX		0xE6
#define M_SPL		0xF1
#define M_SPPT		0xF2
#define M_FPPT		0xF3

#define DUTY_MAX	229	/* 100 % */
#define TICK		(2 * HZ)
#define SMN_TCTL	0x59800	/* temperatura de la CPU, igual que k10temp */

#define CHG_ENABLED	BIT(2)
#define CHG_MIN		60
#define CHG_MAX		100

static DEFINE_MUTEX(ec_lock);
static struct platform_device *pdev;
static int power_mode = -1;	/* -1: el firmware no permite leerlo */

static int ec_get(u32 method, u32 *val)
{
	u32 arg = 0;
	struct acpi_buffer in = { sizeof(arg), &arg };
	struct acpi_buffer out = { ACPI_ALLOCATE_BUFFER, NULL };
	union acpi_object *obj;
	int ret = 0;

	if (ACPI_FAILURE(wmi_evaluate_method(GUID_GET, 0, method, &in, &out)))
		return -EIO;
	obj = out.pointer;
	/* Un metodo inexistente devuelve el argumento (un buffer), no un entero */
	if (obj && obj->type == ACPI_TYPE_INTEGER)
		*val = obj->integer.value;
	else
		ret = -EOPNOTSUPP;
	kfree(obj);
	return ret;
}

static int ec_set(u32 method, u32 arg)
{
	struct acpi_buffer in = { sizeof(arg), &arg };
	struct acpi_buffer out = { ACPI_ALLOCATE_BUFFER, NULL };
	acpi_status st;

	st = wmi_evaluate_method(GUID_SET, 0, method, &in, &out);
	kfree(out.pointer);
	return ACPI_FAILURE(st) ? -EIO : 0;
}

/* Escribe y comprueba que el EC lo ha aceptado */
static int ec_set_checked(u32 method, u32 arg, u32 mask)
{
	u32 now;
	int ret = ec_set(method, arg);

	if (ret)
		return ret;
	msleep(20);
	ret = ec_get(method, &now);
	if (ret)
		return ret;
	return (now & mask) == (arg & mask) ? 0 : -EIO;
}

/* ---- ventiladores ---------------------------------------------------- */

enum { F_NORMAL, F_SILENT, F_GAMING, F_MAX, F_BOOST };
static const char * const fan_modes[] = { "normal", "silent", "gaming", "max", "boost" };

/* "boost": automatico, y al maximo mientras la CPU pase de boost_temp */
static int boost_temp = 75;
static bool boosting;
static int hot, cool;		/* lecturas seguidas por encima y por debajo */
static int fan_want;		/* modo pedido */
static int stopped;		/* lecturas seguidas con los ventiladores parados */
static void fan_tick(struct work_struct *w);
static DECLARE_DELAYED_WORK(fan_work, fan_tick);

static int cpu_temp(void)
{
	u32 v;

	if (amd_smn_read(0, SMN_TCTL, &v) || !v)
		return -EIO;
	return (int)((v >> 21) * 125) / 1000 - ((v & BIT(19)) || (v & 0x30000) == 0x30000 ? 49 : 0);
}

static int duty_read(void)
{
	u32 x, y;

	if (ec_get(M_RDUTY1, &x) || ec_get(M_RDUTY2, &y))
		return -EIO;
	return max(x & 0xff, y & 0xff);
}

static int fan_mode_read(void)
{
	static const u32 m[] = { M_FIXED, M_GAMING, M_SILENT };
	static const int r[] = { F_MAX, F_GAMING, F_SILENT };
	int i, ret;
	u32 v;

	for (i = 0; i < ARRAY_SIZE(m); i++) {
		ret = ec_get(m[i], &v);
		if (ret)
			return ret;
		if (v & 1)
			return r[i];
	}
	return F_NORMAL;
}

static int fan_mode_write(int mode)
{
	int ret;

	/* Siempre se pasa por "normal" (automatico) antes de activar otro */
	ret = ec_set_checked(M_FIXED, 0, 1);
	if (!ret)
		ret = ec_set_checked(M_STEP, 0, 1);
	if (!ret)
		ret = ec_set_checked(M_GAMING, 0, 1);
	if (!ret)
		ret = ec_set_checked(M_SILENT, 0, 1);
	if (ret)
		goto fail;
	switch (mode) {	/* F_BOOST empieza en automatico */
	case F_SILENT:
		/*
		 * Con los ventiladores altos, este firmware los PARA al entrar en
		 * silencioso. Se queda en normal y fan_tick() entra cuando bajen.
		 */
		if (duty_read() <= 35)
			ret = ec_set_checked(M_SILENT, 1, 1);
		break;
	case F_GAMING:
		ret = ec_set_checked(M_GAMING, 1, 1);
		break;
	case F_MAX:
		ret = ec_set(M_DUTY1, DUTY_MAX);
		if (!ret)
			ret = ec_set(M_DUTY2, DUTY_MAX);
		if (!ret)
			ret = ec_set_checked(M_STEP, 1, 1);
		if (!ret)
			ret = ec_set_checked(M_FIXED, 1, 1);
		break;
	}
	if (!ret)
		return 0;
fail:
	/* Ante cualquier duda, automatico */
	ec_set(M_FIXED, 0);
	ec_set(M_STEP, 0);
	ec_set(M_GAMING, 0);
	ec_set(M_SILENT, 0);
	return ret;
}

/* Con ec_lock cogido. Cambia de modo y deja (o no) el vigilante en marcha */
static int fan_mode_set(int mode)
{
	int ret = fan_mode_write(mode);

	fan_want = ret ? F_NORMAL : mode;
	stopped = 0;
	hot = 0;
	cool = 0;
	boosting = false;
	if (fan_want == F_SILENT || fan_want == F_BOOST)
		mod_delayed_work(system_freezable_wq, &fan_work, TICK);
	return ret;
}

static void fan_tick(struct work_struct *w)
{
	int t;
	u32 r1, r2;

	guard(mutex)(&ec_lock);
	if (fan_want != F_SILENT && fan_want != F_BOOST)
		return;
	t = cpu_temp();
	if (t < 0 || ec_get(M_RPM1, &r1) || ec_get(M_RPM2, &r2)) {
		pr_warn("sin lectura de sensores: ventiladores en automatico\n");
		fan_mode_set(F_NORMAL);
		return;
	}
	/* Nunca parados en caliente */
	stopped = (!(r1 & 0xffff) || !(r2 & 0xffff)) && t >= 55 ? stopped + 1 : 0;
	if (stopped >= 3) {
		pr_warn("ventiladores parados a %d C: vuelvo a automatico\n", t);
		fan_mode_set(F_NORMAL);
		return;
	}
	if (fan_want == F_SILENT) {
		if (fan_mode_read() == F_NORMAL && duty_read() <= 35)
			ec_set_checked(M_SILENT, 1, 1);
	} else {
		/* 3 lecturas (6 s) para subir y 10 (20 s) con 15 C menos para bajar */
		hot = t >= boost_temp ? hot + 1 : 0;
		cool = t <= boost_temp - 15 ? cool + 1 : 0;
		if ((!boosting && hot >= 3) || (boosting && cool >= 10)) {
			boosting = !boosting;
			if (fan_mode_write(boosting ? F_MAX : F_NORMAL)) {
				fan_mode_set(F_NORMAL);
				return;
			}
		}
	}
	mod_delayed_work(system_freezable_wq, &fan_work, TICK);
}

static ssize_t fan_mode_show(struct device *dev, struct device_attribute *a, char *buf)
{
	int mode;

	guard(mutex)(&ec_lock);
	mode = fan_mode_read();
	/* silencioso pendiente de que bajen, o refuerzo en cualquiera de sus fases */
	if (mode >= 0 && ((mode == F_NORMAL && fan_want == F_SILENT) || fan_want == F_BOOST))
		mode = fan_want;
	return mode < 0 ? mode : sysfs_emit(buf, "%s\n", fan_modes[mode]);
}

static ssize_t fan_mode_store(struct device *dev, struct device_attribute *a,
			      const char *buf, size_t count)
{
	int ret, mode = sysfs_match_string(fan_modes, buf);

	if (mode < 0)
		return mode;
	guard(mutex)(&ec_lock);
	ret = fan_mode_set(mode);
	return ret ?: count;
}
static DEVICE_ATTR_RW(fan_mode);

/* ---- potencia (modos de fabrica 0-3) ---------------------------------- */

static const char * const power_modes[] = { "eco", "balanced", "turbo", "max" };

static ssize_t power_mode_show(struct device *dev, struct device_attribute *a, char *buf)
{
	guard(mutex)(&ec_lock);
	return sysfs_emit(buf, "%s\n", power_mode < 0 ? "unknown" : power_modes[power_mode]);
}

static ssize_t power_mode_store(struct device *dev, struct device_attribute *a,
				const char *buf, size_t count)
{
	int ret, mode = sysfs_match_string(power_modes, buf);

	if (mode < 0)
		return mode;
	guard(mutex)(&ec_lock);
	ret = ec_set(M_POWER, mode);
	if (ret)
		return ret;
	power_mode = mode;
	return count;
}
static DEVICE_ATTR_RW(power_mode);

static ssize_t boost_temp_show(struct device *dev, struct device_attribute *a, char *buf)
{
	guard(mutex)(&ec_lock);
	return sysfs_emit(buf, "%d\n", boost_temp);
}

static ssize_t boost_temp_store(struct device *dev, struct device_attribute *a,
				const char *buf, size_t count)
{
	int v, ret = kstrtoint(buf, 10, &v);

	if (ret)
		return ret;
	if (v < 60 || v > 85)
		return -EINVAL;
	guard(mutex)(&ec_lock);
	boost_temp = v;
	return count;
}
static DEVICE_ATTR_RW(boost_temp);

static ssize_t fan_duty_show(struct device *dev, struct device_attribute *a, char *buf)
{
	u32 x, y;
	int ret;

	guard(mutex)(&ec_lock);
	ret = ec_get(M_RDUTY1, &x);
	if (!ret)
		ret = ec_get(M_RDUTY2, &y);
	return ret ?: sysfs_emit(buf, "%u %u\n", x & 0xff, y & 0xff);
}
static DEVICE_ATTR_RO(fan_duty);

/* ---- vatios de la CPU: "SPL sPPT fPPT" ---------------------------------- */

static int cpu_w[3];

static ssize_t cpu_limits_show(struct device *dev, struct device_attribute *a, char *buf)
{
	guard(mutex)(&ec_lock);
	return sysfs_emit(buf, "%d %d %d\n", cpu_w[0], cpu_w[1], cpu_w[2]);
}

static ssize_t cpu_limits_store(struct device *dev, struct device_attribute *a,
				const char *buf, size_t count)
{
	int spl, sppt, fppt, ret;

	if (sscanf(buf, "%d %d %d", &spl, &sppt, &fppt) != 3)
		return -EINVAL;
	if (spl < 15 || spl > 25 || fppt < 30 || fppt > 80 || sppt < 30 || sppt > fppt)
		return -EINVAL;
	guard(mutex)(&ec_lock);
	ret = ec_set(M_FPPT, fppt * 1000);
	if (!ret)
		ret = ec_set(M_SPPT, sppt * 1000);
	if (!ret)
		ret = ec_set(M_SPL, spl * 1000);
	if (ret)
		return ret;
	cpu_w[0] = spl;
	cpu_w[1] = sppt;
	cpu_w[2] = fppt;
	return count;
}
static DEVICE_ATTR_RW(cpu_limits);

/* Potencia extra de la dGPU. Solo 0/1: 3 y 4 la expulsan y la recuperan */
static ssize_t gpu_boost_store(struct device *dev, struct device_attribute *a,
			       const char *buf, size_t count)
{
	bool on;
	int ret = kstrtobool(buf, &on);

	if (ret)
		return ret;
	guard(mutex)(&ec_lock);
	return ec_set(M_NVPOWER, on) ?: count;
}
static DEVICE_ATTR_WO(gpu_boost);

static ssize_t mux_show(struct device *dev, struct device_attribute *a, char *buf)
{
	u32 v;
	int ret;

	guard(mutex)(&ec_lock);
	ret = ec_get(M_MUX, &v);
	return ret ?: sysfs_emit(buf, "%u\n", v);
}
static DEVICE_ATTR_RO(mux);

/* ---- interruptores ------------------------------------------------------ */

struct a16_toggle {
	struct device_attribute attr;
	u32 method;
};

static ssize_t toggle_show(struct device *dev, struct device_attribute *a, char *buf)
{
	u32 v;
	int ret;

	guard(mutex)(&ec_lock);
	ret = ec_get(container_of(a, struct a16_toggle, attr)->method, &v);
	return ret ?: sysfs_emit(buf, "%u\n", v);
}

static ssize_t toggle_store(struct device *dev, struct device_attribute *a,
			    const char *buf, size_t count)
{
	bool on;
	int ret = kstrtobool(buf, &on);

	if (ret)
		return ret;
	guard(mutex)(&ec_lock);
	return ec_set_checked(container_of(a, struct a16_toggle, attr)->method, on, 0xff) ?: count;
}

#define A16_TOGGLE(_n, _m) \
	static struct a16_toggle t_##_n = { __ATTR(_n, 0644, toggle_show, toggle_store), _m }
A16_TOGGLE(fn_lock, 0xC9);
A16_TOGGLE(power_led, 0x87);
A16_TOGGLE(battery_led, 0x88);
A16_TOGGLE(boot_animation, 0xA3);

static struct attribute *a16_attrs[] = {
	&dev_attr_fan_mode.attr, &dev_attr_boost_temp.attr, &dev_attr_fan_duty.attr,
	&dev_attr_power_mode.attr, &dev_attr_cpu_limits.attr, &dev_attr_gpu_boost.attr,
	&dev_attr_mux.attr, &t_fn_lock.attr.attr, &t_power_led.attr.attr,
	&t_battery_led.attr.attr, &t_boot_animation.attr.attr, NULL
};
ATTRIBUTE_GROUPS(a16);

/* ---- hwmon: solo lectura ---------------------------------------------- */

static umode_t hw_visible(const void *d, enum hwmon_sensor_types t, u32 attr, int ch)
{
	return 0444;
}

static int hw_read(struct device *dev, enum hwmon_sensor_types type, u32 attr,
		   int ch, long *val)
{
	u32 raw;
	int ret;

	guard(mutex)(&ec_lock);
	if (type == hwmon_fan) {
		ret = ec_get(ch ? M_RPM2 : M_RPM1, &raw);
		if (ret)
			return ret;
		raw &= 0xffff;	/* en el 3WH viene en orden normal; en el 5TH, al reves */
		if (raw > 12000)
			return -ENODATA;
		*val = raw;
		return 0;
	}
	ret = ec_get(ch ? M_TEMP_SYS : M_TEMP_CPU, &raw);
	if (ret)
		return ret;
	*val = (raw & 0xff) * 1000L;
	return 0;
}

static int hw_string(struct device *dev, enum hwmon_sensor_types type, u32 attr,
		     int ch, const char **str)
{
	static const char * const fans[] = { "Ventilador 1", "Ventilador 2" };
	static const char * const temps[] = { "CPU (EC)", "Placa (EC)" };

	*str = type == hwmon_fan ? fans[ch] : temps[ch];
	return 0;
}

static const struct hwmon_ops hw_ops = {
	.is_visible = hw_visible, .read = hw_read, .read_string = hw_string,
};
static const struct hwmon_channel_info * const hw_info[] = {
	HWMON_CHANNEL_INFO(fan, HWMON_F_INPUT | HWMON_F_LABEL, HWMON_F_INPUT | HWMON_F_LABEL),
	HWMON_CHANNEL_INFO(temp, HWMON_T_INPUT | HWMON_T_LABEL, HWMON_T_INPUT | HWMON_T_LABEL),
	NULL
};
static const struct hwmon_chip_info hw_chip = { .ops = &hw_ops, .info = hw_info };

/* ---- limite de carga: interfaz estandar charge_control_end_threshold --- */

static int chg_get(struct power_supply *psy, const struct power_supply_ext *ext,
		   void *data, enum power_supply_property psp,
		   union power_supply_propval *val)
{
	u32 mode, limit;
	int ret;

	guard(mutex)(&ec_lock);
	ret = ec_get(M_CHG_MODE, &mode);
	if (!ret)
		ret = ec_get(M_CHG_LIMIT, &limit);
	if (ret)
		return ret;
	limit &= 0xff;
	val->intval = (mode & CHG_ENABLED) && limit > 0 && limit <= 100 ? limit : 100;
	return 0;
}

static int chg_set(struct power_supply *psy, const struct power_supply_ext *ext,
		   void *data, enum power_supply_property psp,
		   const union power_supply_propval *val)
{
	int ret, v = val->intval;

	if (v < CHG_MIN || v > CHG_MAX)
		return -EINVAL;
	guard(mutex)(&ec_lock);
	/* Primero el limite y despues el modo: nunca queda activo un limite 0 */
	ret = ec_set_checked(M_CHG_LIMIT, v, 0xff);
	if (!ret)
		ret = ec_set_checked(M_CHG_MODE, v < 100 ? CHG_ENABLED : 0, CHG_ENABLED);
	return ret;
}

static int chg_writeable(struct power_supply *psy, const struct power_supply_ext *ext,
			 void *data, enum power_supply_property psp)
{
	return 1;
}

static const enum power_supply_property chg_props[] = {
	POWER_SUPPLY_PROP_CHARGE_CONTROL_END_THRESHOLD,
};
static const struct power_supply_ext chg_ext = {
	.name = "a16_ec",
	.properties = chg_props,
	.num_properties = ARRAY_SIZE(chg_props),
	.get_property = chg_get,
	.set_property = chg_set,
	.property_is_writeable = chg_writeable,
};

static int bat_add(struct power_supply *bat, struct acpi_battery_hook *hook)
{
	return power_supply_register_extension(bat, &chg_ext, &pdev->dev, NULL);
}

static int bat_remove(struct power_supply *bat, struct acpi_battery_hook *hook)
{
	power_supply_unregister_extension(bat, &chg_ext);
	return 0;
}

static struct acpi_battery_hook bat_hook = {
	.name = "Limite de carga A16", .add_battery = bat_add, .remove_battery = bat_remove,
};

/* ---- alta y baja ------------------------------------------------------- */

static int a16_probe(struct platform_device *p)
{
	struct device *hw;
	u32 v;
	int ret;

	/* Si el firmware no contesta como se espera, no se carga nada */
	ret = fan_mode_read();
	if (ret < 0)
		return ret;
	fan_want = ret;
	if (ret == F_MAX)
		fan_mode_set(F_NORMAL);
	ret = ec_get(M_CHG_LIMIT, &v);
	if (ret)
		return ret;

	hw = devm_hwmon_device_register_with_info(&p->dev, "a16_ec", NULL, &hw_chip, NULL);
	return PTR_ERR_OR_ZERO(hw);
}

/* Dormido no hay vigilante: automatico al suspender y reponer al volver */
static int a16_suspend(struct device *dev)
{
	guard(mutex)(&ec_lock);
	if (fan_want == F_BOOST || fan_want == F_MAX)
		fan_mode_write(F_NORMAL);
	return 0;
}

static int a16_resume(struct device *dev)
{
	guard(mutex)(&ec_lock);
	if (fan_want != F_NORMAL)
		fan_mode_set(fan_want);
	return 0;
}
static DEFINE_SIMPLE_DEV_PM_OPS(a16_pm, a16_suspend, a16_resume);

/* Apagar o reiniciar: que el EC no se quede con un valor fijo */
static void a16_shutdown(struct platform_device *p)
{
	cancel_delayed_work_sync(&fan_work);
	guard(mutex)(&ec_lock);
	fan_mode_set(F_NORMAL);
}

static struct platform_driver a16_driver = {
	.shutdown = a16_shutdown,
	.driver = { .name = "a16_ec", .dev_groups = a16_groups, .pm = pm_sleep_ptr(&a16_pm) },
	.probe = a16_probe,
};

static const struct dmi_system_id a16_dmi[] = {
	{ .matches = {
		DMI_EXACT_MATCH(DMI_SYS_VENDOR, "GIGABYTE"),
		DMI_EXACT_MATCH(DMI_PRODUCT_NAME, "GIGABYTE GAMING A16 3WH"),
	} },
	{ }
};
MODULE_DEVICE_TABLE(dmi, a16_dmi);

static int __init a16_init(void)
{
	int ret;

	if (!dmi_check_system(a16_dmi) || !wmi_has_guid(GUID_GET) || !wmi_has_guid(GUID_SET))
		return -ENODEV;

	pdev = platform_device_alloc("a16_ec", PLATFORM_DEVID_NONE);
	if (!pdev)
		return -ENOMEM;
	ret = platform_device_add(pdev);
	if (ret) {
		platform_device_put(pdev);
		return ret;
	}
	ret = platform_driver_probe(&a16_driver, a16_probe);
	if (ret) {
		platform_device_unregister(pdev);
		return ret;
	}
	battery_hook_register(&bat_hook);
	pr_info("listo\n");
	return 0;
}

static void __exit a16_exit(void)
{
	battery_hook_unregister(&bat_hook);
	mutex_lock(&ec_lock);
	fan_mode_set(F_NORMAL);	/* nunca dejar los ventiladores fijos sin nadie al mando */
	mutex_unlock(&ec_lock);
	cancel_delayed_work_sync(&fan_work);
	platform_driver_unregister(&a16_driver);
	platform_device_unregister(pdev);
}

module_init(a16_init);
module_exit(a16_exit);

MODULE_AUTHOR("a16-control");
MODULE_DESCRIPTION("Ventiladores, carga y potencia del GIGABYTE GAMING A16 3WH");
MODULE_LICENSE("GPL");
MODULE_VERSION("2.0");
