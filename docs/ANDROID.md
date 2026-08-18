# AI Operations Agent (`aiops`) — Android / Termux Platform Reference (M8.2)

This document provides Android-specific kernel, USB ConfigFS, and Termux environment reference details for physical deployment.

---

## 1. Verified Hardware & Kernel Baseline

- **Device**: Google Pixel 6a (bluejay)
- **OS Version**: Android 12 (API level 31)
- **Linux Kernel**: 5.10.43-android12-9
- **Control Interface**: Termux v0.118+
- **Root Management**: Magisk v25+
- **Interconnect**: USB OTG (USB-C to USB-A/C cable)

---

## 2. Linux Kernel USB ConfigFS Requirements

The Android kernel must support the following kernel config options:

```text
CONFIG_USB_CONFIGFS=y
CONFIG_USB_CONFIGFS_F_HID=y
CONFIG_USB_CONFIGFS_ACM=y
CONFIG_USB_LIBCOMPOSITE=y
```

---

## 3. Device Nodes & Device Paths

- **USB HID Keyboard Input Node**: `/dev/hidg0`
- **USB CDC-ACM Serial Return Node**: `/dev/ttyGS0`
- **ConfigFS Base Directory**: `/sys/kernel/config/usb_gadget/g1`
- **UDC Controller Path**: `/sys/class/udc/`
