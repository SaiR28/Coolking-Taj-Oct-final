/*
 * Coolking Engineering Temperature Monitoring System
 * ESP32 + DS18B20 Temperature Sensors
 *
 * This code reads multiple DS18B20 temperature sensors and sends
 * the data to the Flask monitoring server via HTTP POST requests.
 *
 * Hardware Requirements:
 * - ESP32 Development Board
 * - DS18B20 Temperature Sensors
 * - 4.7kΩ Pull-up Resistor for OneWire Bus
 *
 * Wiring:
 * - DS18B20 Data Pin -> GPIO 4 (with 4.7kΩ pullup to 3.3V)
 * - DS18B20 VCC -> 3.3V
 * - DS18B20 GND -> GND
 */

#include <WiFi.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include <OneWire.h>
#include <DallasTemperature.h>
#include "esp_wifi.h"

// WiFi Configuration
const char* ssid = "RANE1";
const char* password = "123sai456";

// Server Configuration
const char* serverURL = "http://192.168.0.119:5000/api/submit";

// Hardware Configuration
#define ONE_WIRE_BUS 4        // GPIO pin for OneWire bus
#define TEMPERATURE_PRECISION 12

// Initialize OneWire and DallasTemperature
OneWire oneWire(ONE_WIRE_BUS);
DallasTemperature sensors(&oneWire);

// Device Configuration
String deviceMAC;
unsigned long lastReading = 0;
const unsigned long READING_INTERVAL = 30000; // 30 seconds between readings

// LED Pin for status indication
#define STATUS_LED 2

void setup() {
  Serial.begin(115200);
  delay(1000);

  Serial.println("\n=== Coolking Engineering Monitoring System ===");
  Serial.println("ESP32 Temperature Monitor Starting...");

  // Initialize LED
  pinMode(STATUS_LED, OUTPUT);
  digitalWrite(STATUS_LED, LOW);

  // Initialize WiFi to get proper MAC address
  WiFi.mode(WIFI_STA);
  delay(100);

  // Get MAC address (proper method for ESP32)
  uint8_t mac[6];
  esp_wifi_get_mac(WIFI_IF_STA, mac);
  deviceMAC = String(mac[0], HEX) + ":" +
             String(mac[1], HEX) + ":" +
             String(mac[2], HEX) + ":" +
             String(mac[3], HEX) + ":" +
             String(mac[4], HEX) + ":" +
             String(mac[5], HEX);
  deviceMAC.toLowerCase();

  Serial.printf("Device MAC Address: %s\n", deviceMAC.c_str());

  // Initialize temperature sensors
  sensors.begin();
  Serial.printf("Found %d temperature sensors\n", sensors.getDeviceCount());

  // Set precision for all sensors
  sensors.setResolution(TEMPERATURE_PRECISION);

  // Connect to WiFi
  connectToWiFi();

  // Print final MAC address after WiFi connection
  Serial.printf("Final MAC Address: %s\n", WiFi.macAddress().c_str());
  deviceMAC = WiFi.macAddress();
  deviceMAC.toLowerCase();

  // Initial sensor scan
  scanAndPrintSensors();

  Serial.println("System ready! Starting temperature monitoring...\n");
}

void loop() {
  // Check WiFi connection
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("WiFi disconnected! Attempting to reconnect...");
    connectToWiFi();
    return;
  }

  // Take temperature readings at specified interval
  if (millis() - lastReading >= READING_INTERVAL) {
    digitalWrite(STATUS_LED, HIGH); // Turn on LED during reading

    readAndSendTemperatures();

    digitalWrite(STATUS_LED, LOW); // Turn off LED
    lastReading = millis();
  }

  delay(1000); // Small delay to prevent excessive CPU usage
}

void connectToWiFi() {
  Serial.printf("Connecting to WiFi network: %s", ssid);
  WiFi.begin(ssid, password);

  int attempts = 0;
  while (WiFi.status() != WL_CONNECTED && attempts < 30) {
    delay(500);
    Serial.print(".");
    attempts++;
  }

  if (WiFi.status() == WL_CONNECTED) {
    Serial.println("\nWiFi connected successfully!");
    Serial.printf("IP Address: %s\n", WiFi.localIP().toString().c_str());
    Serial.printf("Signal Strength: %d dBm\n", WiFi.RSSI());

    // Blink LED to indicate successful connection
    for (int i = 0; i < 3; i++) {
      digitalWrite(STATUS_LED, HIGH);
      delay(200);
      digitalWrite(STATUS_LED, LOW);
      delay(200);
    }
  } else {
    Serial.println("\nFailed to connect to WiFi!");
    Serial.println("Please check your WiFi credentials and try again.");
  }
}

void scanAndPrintSensors() {
  Serial.println("\n--- Scanning for DS18B20 Sensors ---");

  int deviceCount = sensors.getDeviceCount();
  Serial.printf("Total sensors found: %d\n", deviceCount);

  if (deviceCount == 0) {
    Serial.println("WARNING: No DS18B20 sensors detected!");
    Serial.println("Please check your wiring and connections.");
    return;
  }

  DeviceAddress deviceAddress;
  for (int i = 0; i < deviceCount; i++) {
    if (sensors.getAddress(deviceAddress, i)) {
      Serial.printf("Sensor %d Address: ", i + 1);
      printAddress(deviceAddress);
      Serial.println();
    }
  }
  Serial.println("--- End Sensor Scan ---\n");
}

void readAndSendTemperatures() {
  Serial.println("=== Reading Temperature Sensors ===");

  // Request temperatures from all sensors
  sensors.requestTemperatures();

  int deviceCount = sensors.getDeviceCount();

  if (deviceCount == 0) {
    Serial.println("No sensors found! Skipping this reading cycle.");
    return;
  }

  // Create JSON payload
  DynamicJsonDocument doc(2048);
  JsonArray sensorArray = doc.createNestedArray("sensors");

  DeviceAddress deviceAddress;
  bool hasValidReadings = false;

  for (int i = 0; i < deviceCount; i++) {
    if (sensors.getAddress(deviceAddress, i)) {
      float tempC = sensors.getTempC(deviceAddress);

      // Create address string in the format expected by the server
      String addressStr = formatAddress(deviceAddress);

      // Create sensor data object
      JsonObject sensorData = sensorArray.createNestedObject();
      sensorData["address"] = addressStr;

      if (tempC != DEVICE_DISCONNECTED_C) {
        sensorData["temperature"] = round(tempC * 100.0) / 100.0; // Round to 2 decimal places
        sensorData["error"] = nullptr;

        Serial.printf("Sensor %s: %.2f°C\n", addressStr.c_str(), tempC);
        hasValidReadings = true;
      } else {
        sensorData["temperature"] = nullptr;
        sensorData["error"] = "Sensor disconnected";

        Serial.printf("Sensor %s: ERROR - Disconnected\n", addressStr.c_str());
      }
    }
  }

  if (!hasValidReadings) {
    Serial.println("No valid temperature readings obtained!");
    return;
  }

  // Send data to server
  sendDataToServer(doc);
}

void sendDataToServer(DynamicJsonDocument& doc) {
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("WiFi not connected! Cannot send data.");
    return;
  }

  HTTPClient http;
  http.begin(serverURL);
  http.addHeader("Content-Type", "application/json");
  http.addHeader("X-MAC-Address", deviceMAC);

  String jsonString;
  serializeJson(doc, jsonString);

  Serial.println("Sending data to server...");
  Serial.printf("URL: %s\n", serverURL);
  Serial.printf("MAC: %s\n", deviceMAC.c_str());
  Serial.printf("Payload: %s\n", jsonString.c_str());

  int httpResponseCode = http.POST(jsonString);

  if (httpResponseCode > 0) {
    String response = http.getString();
    Serial.printf("HTTP Response Code: %d\n", httpResponseCode);
    Serial.printf("Server Response: %s\n", response.c_str());

    if (httpResponseCode == 201) {
      Serial.println("✓ Data sent successfully!");
    } else if (httpResponseCode == 403) {
      Serial.println("✗ ERROR: Unauthorized MAC address!");
      Serial.println("Please add this MAC address to the server whitelist:");
      Serial.println(deviceMAC);
    } else {
      Serial.printf("✗ Unexpected response code: %d\n", httpResponseCode);
    }
  } else {
    Serial.printf("✗ HTTP Error: %s\n", http.errorToString(httpResponseCode).c_str());
    Serial.println("Please check server connectivity and URL.");
  }

  http.end();
  Serial.println("=== End Temperature Reading Cycle ===\n");
}

String formatAddress(DeviceAddress deviceAddress) {
  String addressStr = "";
  for (uint8_t i = 0; i < 8; i++) {
    if (i > 0) addressStr += "-";
    if (deviceAddress[i] < 16) addressStr += "0";
    addressStr += String(deviceAddress[i], HEX);
  }
  addressStr.toUpperCase();
  return addressStr;
}

void printAddress(DeviceAddress deviceAddress) {
  for (uint8_t i = 0; i < 8; i++) {
    if (deviceAddress[i] < 16) Serial.print("0");
    Serial.print(deviceAddress[i], HEX);
    if (i < 7) Serial.print(":");
  }
}

// Error handling and diagnostics
void printDiagnostics() {
  Serial.println("\n=== System Diagnostics ===");
  Serial.printf("WiFi Status: %s\n", WiFi.status() == WL_CONNECTED ? "Connected" : "Disconnected");
  Serial.printf("IP Address: %s\n", WiFi.localIP().toString().c_str());
  Serial.printf("MAC Address: %s\n", deviceMAC.c_str());
  Serial.printf("Signal Strength: %d dBm\n", WiFi.RSSI());
  Serial.printf("Free Heap: %d bytes\n", ESP.getFreeHeap());
  Serial.printf("Uptime: %lu seconds\n", millis() / 1000);
  Serial.printf("Sensor Count: %d\n", sensors.getDeviceCount());
  Serial.println("=== End Diagnostics ===\n");
}