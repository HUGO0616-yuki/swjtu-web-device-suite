# TODO GNSS客户端，采用MQTT协议发送数据
import logging
import socket
import base64
import serial
import pynmea2
import datetime
import time
import paho.mqtt.client as mqtt
import json
import csv
import sys
import os
from Config_Ntrip import *


class GNSSClient:
    def __init__(self):
        self.setup_logging()
        self.rtk = None
        self.ntrip = None
        self.mqtt_client = None
        self.csv_file = None
        self.setup_files()

    def setup_logging(self):
        """Setup logging configuration"""
        log_file = os.path.join(LOG_DIR, f"gnss_client_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.log")
        logging.basicConfig(
            level=LOG_CONFIG["level"],
            format=LOG_CONFIG["format"],
            datefmt=LOG_CONFIG["date_format"],
            handlers=[
                logging.FileHandler(log_file),
                logging.StreamHandler(sys.stdout)
            ]
        )
        self.logger = logging.getLogger(__name__)
        self.logger.info("GNSS Client initialized")

    def setup_files(self):
        """Setup data files"""
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        self.csv_file = os.path.join(DATA_DIR, f"gnss_data_{timestamp}.csv")
        self.logger.info(f"Data will be saved to: {self.csv_file}")

    def write_to_csv(self, data):
        """Write GNSS data to CSV file"""
        try:
            with open(self.csv_file, 'a', newline='') as csvfile:
                fieldnames = ["type", "timestamp", "status", "latitude", "longitude"]
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                if csvfile.tell() == 0:
                    writer.writeheader()
                writer.writerow(data)
            self.logger.debug(f"Data written to CSV: {data}")
        except Exception as e:
            self.logger.error(f"Error writing to CSV: {str(e)}")

    def setup_mqtt(self):
        """Setup MQTT connection"""
        client_id = f"{MQTT_CONFIG['client_id_prefix']}{int(time.time())}"
        self.mqtt_client = mqtt.Client(client_id=client_id)
        self.mqtt_client.username_pw_set(MQTT_CONFIG["username"], MQTT_CONFIG["password"])
        self.mqtt_client.on_connect = self.on_connect
        self.mqtt_client.on_publish = self.on_publish
        self.mqtt_client.clean_session = False
        self.mqtt_client.connect(MQTT_CONFIG["broker"], MQTT_CONFIG["port"], MQTT_CONFIG["keepalive"])
        self.mqtt_client.loop_start()
        self.logger.info("MQTT client initialized")

    def on_connect(self, client, userdata, flags, rc):
        """MQTT connection callback"""
        if rc == 0:
            self.logger.info("Successfully connected to MQTT broker")
        else:
            self.logger.error(f"Failed to connect to MQTT broker with result code {rc}")

    def on_publish(self, client, userdata, mid):
        """MQTT publish callback"""
        self.logger.debug(f"Message published with mid: {mid}")

    def setup_serial(self):
        """Setup serial connection"""
        try:
            self.rtk = serial.Serial(
                SERIAL_CONFIG["port"],
                SERIAL_CONFIG["baudrate"],
                timeout=SERIAL_CONFIG["timeout"]
            )
            self.logger.info(f"Serial connection established on {SERIAL_CONFIG['port']}")

            # Configure GPS module
            self.configure_gps()
        except Exception as e:
            self.logger.error(f"Failed to establish serial connection: {str(e)}")
            raise

    def configure_gps(self):
        """Configure GPS module with necessary commands"""
        try:
            # Define all configuration commands
            config_commands = [
                "rtktype Rover",
                "unlogall",
                # "log rtcm1074 ontime 0.1",
                # "log rtcm1084 ontime 0.1",
                # "log rtcm1094 ontime 0.1",
                # "log rtcm1114 ontime 0.1",
                # "log rtcm1124 ontime 0.1",
                # "log rtcm1004 ontime 0.1",
                # "log rtcm1033 ontime 0.1",
                # "log GPGGA ontime 0.1",
                "log GPGGA ontime 0.1"
                "Saveconfig"
            ]

            self.logger.info("Starting GPS module configuration...")

            # Send commands in batches
            for i, cmd in enumerate(config_commands):
                # Add carriage return and newline
                full_cmd = f"{cmd}\r\n"
                self.rtk.write(full_cmd.encode())

                # Wait for command to be processed
                time.sleep(0.1)

                # Read response
                response = self.rtk.readline()
                self.logger.debug(f"Command '{cmd}' response: {response.decode('ascii', errors='ignore')}")

                # Log progress every 5 commands
                if (i + 1) % 5 == 0:
                    self.logger.info(f"Configuration progress: {i + 1}/{len(config_commands)} commands sent")

            # Final wait to ensure all commands are processed
            time.sleep(0.5)

            # Clear any remaining responses
            while self.rtk.in_waiting:
                self.rtk.readline()

            self.logger.info("GPS module configuration completed successfully")

        except Exception as e:
            self.logger.error(f"Error configuring GPS module: {str(e)}")
            raise

    def setup_ntrip(self):
        """Setup NTRIP connection"""
        try:
            self.ntrip = socket.socket()
            self.ntrip.connect((NTRIP_CONFIG["ip"], NTRIP_CONFIG["port"]))
            user_pwd = base64.b64encode(
                bytes(f"{NTRIP_CONFIG['username']}:{NTRIP_CONFIG['password']}", 'utf-8')
            ).decode("utf-8")
            http_head = (
                f"GET /{NTRIP_CONFIG['mountpoint']} HTTP/1.0\r\n"
                f"User-Agent: NTRIP GNSSInternetRadio/1.4.10\r\n"
                f"Accept: */*\r\n"
                f"Connection: close\r\n"
                f"Authorization: Basic {user_pwd}\r\n\r\n"
            )
            self.ntrip.send(http_head.encode())
            response = self.ntrip.recv(1024)
            self.logger.info(f"NTRIP connection established. Response: {response}")

            # Wait for GGA data and send it to NTRIP server
            self.logger.info("Waiting for GGA data to send to NTRIP server...")
            while True:
                data = self.rtk.readline()
                if data:
                    str_nmea = data.decode("ascii")
                    seg = str_nmea.split(',')
                    if seg[0] in ["$GNGGA", "$GPGGA"]:
                        if len(seg[6]) and seg[6] != '0':
                            gga_data = str_nmea + "\r\n\r\n"
                            self.logger.info(f"Found GGA data: {gga_data}")
                            self.ntrip.send(gga_data.encode())
                            self.logger.info("GGA data sent to NTRIP server")
                            break
        except Exception as e:
            self.logger.error(f"Failed to establish NTRIP connection: {str(e)}")
            raise

    def process_gnss_data(self, sentence):
        """Process GNSS data and publish to MQTT"""
        try:
            msg = pynmea2.parse(sentence)
            if msg.sentence_type == 'GGA':
                gnss_data = {
                    "type": msg.sentence_type,
                    "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f"),
                    "status": msg.gps_qual,
                    "latitude": msg.latitude,
                    "longitude": msg.longitude
                }

                self.mqtt_client.publish(
                    MQTT_CONFIG["topic"],
                    json.dumps(gnss_data),
                    qos=MQTT_CONFIG["qos"]
                )
                self.write_to_csv(gnss_data)
                self.logger.info(f"Published GNSS data: {gnss_data}")
        except pynmea2.ParseError as e:
            self.logger.error(f"Error parsing NMEA sentence: {str(e)}")
        except Exception as e:
            self.logger.error(f"Error processing GNSS data: {str(e)}")

    def run(self):
        """Main execution loop"""
        try:
            self.setup_serial()
            self.setup_mqtt()
            self.setup_ntrip()  # This will now wait for GGA data before proceeding

            self.logger.info("Starting main data processing loop...")
            while True:
                # Read RTK data
                raw_data = self.rtk.read(102400)
                if raw_data:
                    decoded_data = raw_data.decode("ascii").strip().split('\n')
                    for sentence in decoded_data:
                        if sentence:
                            self.process_gnss_data(sentence)

                # Handle NTRIP data
                try:
                    data = self.ntrip.recv(102400)
                    if data:
                        self.rtk.write(data)
                except socket.timeout:
                    continue
                except Exception as e:
                    self.logger.error(f"Error handling NTRIP data: {str(e)}")

        except KeyboardInterrupt:
            self.logger.info("Shutting down GNSS client...")
        except Exception as e:
            self.logger.error(f"Unexpected error: {str(e)}")
        finally:
            self.cleanup()

    def cleanup(self):
        """Cleanup resources"""
        if self.rtk:
            self.rtk.close()
        if self.ntrip:
            self.ntrip.close()
        if self.mqtt_client:
            self.mqtt_client.loop_stop()
            self.mqtt_client.disconnect()
        self.logger.info("GNSS client shutdown complete")


if __name__ == '__main__':
    client = GNSSClient()
    client.run()
