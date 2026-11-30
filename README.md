# Agri-Bot (Raspberry Pi 5)

Python-based server and client control system for a Raspberry Pi 5 agricultural robot equipped with a camera module and robotic arms for crop inspection and manipulation.

---

## Hardware & OS Requirements

* **Board:** Raspberry Pi 5 (64-bit Raspberry Pi OS Bookworm or Ubuntu 24.04 LTS)
* **Power Supply:** Official 27W (5V/5A) USB-C PD power supply
* **Camera:** Raspberry Pi Camera Module or USB webcam
* **Actuators:** Robotic arm servos / motor controller board
* **Network:** Local Wi-Fi or Ethernet connection for SSH and client-server communication

---

## Installation & Setup

### 1. Clone the Repository
```bash
git clone [https://github.com/tanvir-tasin/agri-bot.git](https://github.com/tanvir-tasin/agri-bot.git)
cd agri-bot
```

### 2. Install System Dependencies
Update your system packages and install Python build tools, OpenCV/vision dependencies, and hardware libraries:
```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3-pip python3-venv python3-dev git libcap-dev libgl1 libglib2.0-0
```

*(Optional — Raspberry Pi OS only)* Enable **Camera**, **I2C**, and **SPI** interfaces if required by your sensors or servo drivers:
```bash
sudo raspi-config
# Go to: Interface Options -> Enable Camera / I2C / SPI -> Finish and reboot if prompted
```

### 3. Create and Activate a Virtual Environment
```bash
python3 -m venv robot_env
source robot_env/bin/activate
```

### 4. Install Python Packages
```bash
pip install --upgrade pip
pip install -r requirements.txt
```
*(If `requirements.txt` is not present yet, install the core packages manually: `pip install tensorflow opencv-python numpy flask fastapi uvicorn` along with your GPIO/servo driver library.)*

---

## Running the Agri-Bot

1. **Connect to the Raspberry Pi 5 via SSH** from your computer or phone:
   ```bash
   ssh pi@raspberrypi.local
   cd ~/agri-bot
   source robot_env/bin/activate
   ```
2. **Start the Python backend server** inside `bluefox/`:
   ```bash
   cd bluefox
   python3 server.py
   ```
   *(Replace `server.py` with your main server entry script inside `bluefox/`.)*
3. **Operate from your control device** by running the client script or connecting to the Raspberry Pi's local IP address and configured port.

---

## Project Structure

```text
agri-bot/
├── bluefox/           # Raspberry Pi 5 Python server, camera, and robotic arm control scripts
├── requirements.txt   # Python dependencies
├── .gitignore         # Excludes virtual environments and local caches
└── README.md          # Setup and usage documentation
```

---

## Roadmap

* [x] Raspberry Pi 5 Python server/client architecture for camera & robotic arm control
* [ ] Browser-based mobile and desktop Web UI dashboard
