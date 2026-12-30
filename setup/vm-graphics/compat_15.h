/*
 * Two functions the VirtIO graphics driver uses that FreeBSD 15's LinuxKPI does not have.
 * Force-included when building Daemonarchy's drm-612-kmod for FreeBSD 15. Virtual machines only.
 */
#ifndef PANGEAHILLS_COMPAT_15_H
#define PANGEAHILLS_COMPAT_15_H
#include <sys/param.h>
#if __FreeBSD_version < 1600000
#include <sys/systm.h>
#include <linux/pci.h>
#include <linux/uaccess.h>
#include <dev/pci/pcireg.h>
#include <dev/pci/pcivar.h>

/*
 * pdev->class holds only the class byte on FreeBSD 15, so ask the bus. The parentheses around
 * pci_get_class keep linux/pci.h's macro of the same name out of it.
 */
static inline bool
pci_is_vga(struct pci_dev *pdev)
{
	device_t d = pdev->dev.bsddev;

	return (((pci_get_class)(d) == PCIC_DISPLAY &&
	    pci_get_subclass(d) == PCIS_DISPLAY_VGA) ||
	    ((pci_get_class)(d) == PCIC_OLD &&
	    pci_get_subclass(d) == PCIS_OLD_VGA));
}

/* Linux returns the length without the NUL, or count when no NUL fitted. */
static inline long
strncpy_from_user(char *dst, const char __user *src, long count)
{
	size_t done = 0;
	int error;

	if (count <= 0)
		return (0);
	error = copyinstr(src, dst, count, &done);
	if (error == 0)
		return ((long)done - 1);
	if (error == ENAMETOOLONG)
		return (count);
	return (-EFAULT);
}
#endif
#endif
