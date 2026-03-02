# Ubuntu Lockscreen Unlocker

A Python-based virtual keyboard tool to simulate keyboard input on the Ubuntu lock screen using the `uinput` kernel module.

## Features

- ✅ Works on Ubuntu lock screen (GNOME/GDM)
- ✅ Simulates real keyboard input via virtual input device
- ✅ Supports full unlock flow: Wake → Type Password → Submit
- ✅ Adjustable typing speed and delays
- ✅ No physical keyboard required

## Requirements

- Ubuntu 20.04+ (or other GNOME-based distributions)
- Python 3.6+
- `evdev` Python library
- Root privileges (for `/dev/uinput` access)

## Installation

### 1. Install Dependencies

```bash
sudo apt update
sudo apt install -y python3-evdev
```

### 2. Load uinput Module

```bash
sudo modprobe uinput
```

To load automatically on boot:
```bash
echo "uinput" | sudo tee /etc/modules-load.d/uinput.conf
```

### 3. Setup udev Rules (Optional but recommended)

```bash
sudo cp 99-uinput.rules /etc/udev/rules.d/
sudo udevadm control --reload-rules
sudo udevadm trigger
```

## Usage

### Quick Test

```bash
# Run with 20-second delay to lock screen manually
sudo ./unlock_slow.sh "your_password" 20
```

**Steps:**
1. Run the command above
2. Immediately lock your screen (`Super + L`)
3. Wait for the program to unlock your screen automatically

### Advanced Usage

```bash
# Basic unlock (fast version)
sudo python3 lockscreen_keyboard_full.py "your_password"

# Without wake (if password field is already active)
sudo python3 lockscreen_keyboard_full.py "your_password" --no-wake

# Custom delays
sudo python3 lockscreen_keyboard_full.py "your_password" --wake-delay 2.0 --start-delay 1.0

# Read password from file (more secure)
echo "your_password" > ~/.password.txt
sudo python3 lockscreen_keyboard_full.py --password-file ~/.password.txt
chmod 600 ~/.password.txt
```

## Files

| File | Description |
|------|-------------|
| `unlock_slow.sh` | **Recommended** - Slow, reliable unlock script |
| `lockscreen_keyboard_full.py` | Full-featured Python unlocker |
| `lockscreen_keyboard.py` | Simple keyboard simulator |
| `test_unlock_full.sh` | Test script with countdown |
| `99-uinput.rules` | udev rules for device permissions |

## How It Works

1. **Create Virtual Device**: Uses Linux `uinput` to create a virtual keyboard device
2. **Wake Screen**: Sends `Enter` key to wake up the lock screen
3. **Type Password**: Simulates keystrokes for each character
4. **Submit**: Sends `Enter` to submit the password

The virtual device appears as a real keyboard to the system, allowing input even when the screen is locked.

## Troubleshooting

### "Permission Denied" Error
```bash
# Run with sudo
sudo ./unlock_slow.sh "password"
```

### "Invalid argument" Error
The `uinput` module may not be loaded:
```bash
sudo modprobe uinput
```

### Characters Not Received
Use the slow version which has longer delays between keystrokes:
```bash
sudo ./unlock_slow.sh "password"
```

### Lock Screen Not Responding to Input
Some lock screens may require mouse click to focus. Try:
1. Manually click the password field
2. Then run the unlocker

## Security Warning

⚠️ **This tool is for legitimate automation purposes only.**

- Never store passwords in plain text files without proper permissions
- Be cautious when using on shared systems
- Consider using password managers with proper encryption

## License

MIT License - See [LICENSE](LICENSE) file

## Author

Created for Ubuntu lock screen automation.
