/*
  Batterion - ESP32 battery monitor (sends real readings to the Batterion server)

  PARTS (small bench pack first, up to ~24V / 3A!):
    ESP32 board, INA219 module (voltage + current), DS18B20 temperature sensor, 4.7k resistor
  WIRING:
    INA219 : VCC->3.3V, GND->GND, SDA->GPIO21, SCL->GPIO22
             battery + -> INA219 Vin+ ;  INA219 Vin- -> load + ;  battery - and load - to common GND
    DS18B20: red->3.3V, black->GND, yellow(data)->GPIO4, 4.7k resistor between data and 3.3V.
             Tape the sensor to the battery pack.
  LIBRARIES (Arduino IDE > Library Manager): Adafruit INA219, OneWire, DallasTemperature
  NOTE: INA219 handles max 26V. A 48V scooter pack needs a different, isolated sensor. Be careful and safe.
*/
#include <WiFi.h>
#include <HTTPClient.h>
#include <Wire.h>
#include <Adafruit_INA219.h>
#include <OneWire.h>
#include <DallasTemperature.h>

// ---------- CHANGE THESE ----------
const char* WIFI_SSID  = "YOUR_WIFI_NAME";
const char* WIFI_PASS  = "YOUR_WIFI_PASSWORD";
const char* SERVER_URL = "http://192.168.1.50:5000/api/ingest";   // your PC's IP address + :5000
const char* VEHICLE_ID = "BENCH-001";                              // must exist in software/vehicles.json
const char* DEVICE_KEY = "bench-key";                              // must match that vehicle's device_key
// -----------------------------------

Adafruit_INA219 ina;
OneWire oneWire(4);
DallasTemperature tempSensor(&oneWire);

void setup() {
  Serial.begin(115200);
  if (!ina.begin()) { Serial.println("INA219 not found - check wiring"); while (true) delay(1000); }
  tempSensor.begin();
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  Serial.print("Connecting WiFi");
  while (WiFi.status() != WL_CONNECTED) { delay(500); Serial.print("."); }
  Serial.println("\nConnected. IP: " + WiFi.localIP().toString());
}

void loop() {
  float volts = ina.getBusVoltage_V();
  float amps  = ina.getCurrent_mA() / 1000.0;     // + discharging, - charging (depends on wiring direction)
  tempSensor.requestTemperatures();
  float temp = tempSensor.getTempCByIndex(0);

  if (temp == DEVICE_DISCONNECTED_C) {
    Serial.println("Temperature sensor not connected - not sending");
  } else if (WiFi.status() == WL_CONNECTED) {
    String body = "{\"vehicle_id\":\"" + String(VEHICLE_ID) + "\",\"voltage\":" + String(volts, 2) +
                  ",\"current\":" + String(amps, 2) + ",\"temperature\":" + String(temp, 1) + "}";
    HTTPClient http;
    http.begin(SERVER_URL);
    http.addHeader("Content-Type", "application/json");
    http.addHeader("X-Device-Key", DEVICE_KEY);
    int code = http.POST(body);
    Serial.printf("%s -> HTTP %d\n", body.c_str(), code);
    http.end();
  } else {
    WiFi.reconnect();
  }
  delay(1000);                                    // one reading per second
}
