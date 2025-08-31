import logging
import logging.config
import yaml
import os

def configure_logging():
    log_config_path = os.path.join(os.path.dirname(__file__), 'config', 'logging.yaml')
    if os.path.exists(log_config_path):
        with open(log_config_path, 'r') as f:
            config = yaml.safe_load(f)
        logging.config.dictConfig(config)
        print("Logging configured using logging.yaml")
    else:
        logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
        print("Logging configured using basicConfig (logging.yaml not found).")