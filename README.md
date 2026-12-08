# BATTERION – Real-Time EV Battery Monitoring System

BATTERION is a smart EV battery monitoring and behaviour analysis system designed to monitor battery parameters, detect abnormal conditions, and visualize battery behaviour through an interactive 3D digital twin.

The system supports both software-based simulation and real hardware monitoring using an ESP32, INA219 current/voltage sensor, and DS18B20 temperature sensor.

## Key Features

- Real-time battery monitoring
- Voltage, current and temperature measurement
- Battery-specific safety limits
- AI-based anomaly detection using Isolation Forest
- SQLite database for storing battery readings
- Abnormal-condition alerts
- Multiple vehicle and battery configurations
- Customer vehicle registration
- Interactive Three.js 3D battery visualization
- Exploded view and cutaway inspection
- Cell-level temperature visualization
- ESP32 hardware integration
- Software-based battery simulation

## Project Architecture

```text
BATTERION/
│
├── software/
│   ├── app.py
│   ├── device_simulator.py
│   ├── requirements.txt
│   ├── vehicles.json
│   └── vehicles_registered.json
│
├── twin/
│   └── Three.js 3D monitoring application
│
├── esp32/
│   └── battery_monitor.ino
│
├── twin_only/
│   └── Standalone 3D visualization
│
└── README.md
```

### 1. software/

Python Flask backend responsible for:
- Receiving readings from devices
- Storing readings in SQLite
- Checking battery-specific safety limits
- Performing AI anomaly detection
- Serving the 3D monitoring application
- Managing registered vehicles

### 2. twin/

Interactive Three.js 3D battery digital twin with live monitoring.

### 3. esp32/

Arduino firmware for real hardware integration using:
- ESP32
- INA219 voltage/current sensor
- DS18B20 temperature sensor

### 4. twin_only/

Standalone version of the 3D battery visualization. It can be opened directly using a browser without running the Python server.

## Technology Stack

- Python
- Flask
- SQLite
- Scikit-learn
- Isolation Forest
- NumPy
- Pandas
- HTML, CSS and JavaScript
- Three.js
- Arduino IDE
- ESP32
- INA219
- DS18B20

## Running Without Hardware

The project can be tested without connecting physical sensors.

### Step 1: Install dependencies

Open the terminal:

```bash
cd software
pip install -r requirements.txt
```

### Step 2: Start the Python server

Open Terminal 1:

```bash
cd software
python app.py
```

Keep this terminal running.

### Step 3: Start the device simulator

Open Terminal 2:

```bash
cd software
python device_simulator.py
```

The simulator generates battery readings.

Available test scenarios:

- normal
- overheat
- voltage
- current
- imbalance

### Step 4: Open the dashboard

Open your browser:

http://127.0.0.1:5000

Select a vehicle and start live monitoring.

**Built-in Demo Feed:** If no real device is sending readings, the dashboard can use a built-in demo battery for any vehicle. Select a Demo scenario next to Start. The simulator is not required for this mode.

Set `BATTERION_DEMO=0` to disable the built-in demo feed.

## Running With Real Hardware

1. Connect the PC and ESP32 to the same Wi-Fi network.
2. Find the PC's IP address using:

```bash
ipconfig
```

3. Update `SERVER_URL` in:

```text
esp32/battery_monitor.ino
```

4. Upload the Arduino sketch to the ESP32.
5. Start the Python server:

```bash
cd software
python app.py
```

6. Allow the application through Windows Firewall if prompted.
7. Open the dashboard and select `BENCH-001`.
8. Start live monitoring.

## Adding Your Own Battery

Edit:

```text
software/vehicles.json
```

Configure:
- id
- chemistry
- series_cells
- capacity_ah
- max_current_a
- device_key

Safety limits are calculated automatically based on the battery configuration.

## Registering a Customer Vehicle

Use the `+ Register vehicle` option in the dashboard.

Enter:
- Manufacturer
- Model
- Registration number
- Battery serial number
- BMS serial number
- Battery type
- Capacity in kWh

Vehicle information is saved in:

```text
software/vehicles_registered.json
```

The dashboard generates a device key that must be configured in the ESP32 or simulator as the server/device key.

Battery pack size is estimated from the entered kWh capacity.

## 3D Digital Twin Features

The interactive 3D battery model supports:

- 3D perspective
- Top view
- Bottom view
- Front view
- Side view
- Exploded view
- Sealed case view
- Cutaway visualization
- Battery component labels

The hottest battery cell is highlighted in red as its temperature rises.

## Future Scope

- Advanced battery health prediction
- Improved real-world anomaly detection
- Additional battery chemistry support
- Cloud-based monitoring
- Multiple EV fleet monitoring
- Enhanced thermal behaviour analysis

## Project Goal

To develop an intelligent EV battery monitoring system that combines real-time sensor data, AI-based anomaly detection, battery-specific safety analysis, and interactive 3D visualization to improve battery monitoring and safety.

---

**Project Name:** BATTERION  
**Domain:** Electric Vehicles | Artificial Intelligence | IoT | Battery Management Systems  
**Project Type:** Software + Hardware Integrated System