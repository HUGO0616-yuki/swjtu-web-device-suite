# TODO GNSS订阅端，客户端采用MQTT协议发送数据，订阅端订阅并查看数据
import paho.mqtt.client as mqtt
import json
import csv
import datetime
import time
import logging
import sys
import os
from Config_Ntrip import *


class GNSSSubscriber:
    def __init__(self):
        self.setup_logging()
        self.mqtt_client = None
        self.csv_file = None
        self.setup_files()

    def setup_logging(self):
        """Setup logging configuration"""
        log_file = os.path.join(LOG_DIR, f"gnss_subscriber_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.log")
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
        self.logger.info("GNSS Subscriber initialized")

    def setup_files(self):
        """Setup data files"""
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        self.csv_file = os.path.join(DATA_DIR, f"received_gnss_{timestamp}.csv")
        self.logger.info(f"Data will be saved to: {self.csv_file}")

    def write_to_csv(self, data):
        """Write received GNSS data to CSV file"""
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
        client_id = f"subscriber_{int(time.time())}"
        self.mqtt_client = mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION2, client_id=client_id)
        self.mqtt_client.username_pw_set("WindowsData", "12345678")
        self.mqtt_client.on_connect = self.on_connect
        self.mqtt_client.on_message = self.on_message
        self.mqtt_client.connect(MQTT_CONFIG["broker"], MQTT_CONFIG["port"], MQTT_CONFIG["keepalive"])
        self.logger.info("MQTT client initialized")

    def on_connect(self, client, userdata, flags, reason_code, properties):
        """MQTT connection callback"""
        if reason_code == 0:
            self.logger.info("Successfully connected to MQTT broker")
            client.subscribe(MQTT_CONFIG["topic"])
            self.logger.info(f"Subscribed to topic: {MQTT_CONFIG['topic']}")
        else:
            self.logger.error(f"Failed to connect to MQTT broker with reason code {reason_code}")

    def on_message(self, client, userdata, msg):
        """MQTT message callback"""
        try:
            payload = json.loads(msg.payload.decode())
            self.logger.info(f"Received message @ {payload['timestamp']}")
            self.write_to_csv(payload)
        except json.JSONDecodeError as e:
            self.logger.error(f"Error decoding JSON message: {str(e)}")
        except Exception as e:
            self.logger.error(f"Error processing message: {str(e)}")

    def run(self):
        """Main execution loop"""
        try:
            self.setup_mqtt()
            self.logger.info("Start listening for GNSS data...")
            self.mqtt_client.loop_forever()
        except KeyboardInterrupt:
            self.logger.info("Shutting down GNSS subscriber...")
        except Exception as e:
            self.logger.error(f"Unexpected error: {str(e)}")
        finally:
            self.cleanup()

    def cleanup(self):
        """Cleanup resources"""
        if self.mqtt_client:
            self.mqtt_client.disconnect()
        self.logger.info("GNSS subscriber shutdown complete")


if __name__ == '__main__':
    subscriber = GNSSSubscriber()
    subscriber.run()
