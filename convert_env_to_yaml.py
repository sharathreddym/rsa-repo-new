import re
import yaml
import sys
import json
 
 
def convert_env_to_yaml(config_file_path, json_file, yaml_file_path):
    """
    Convert a .env file to a YAML file with URL replacements.
 
    Parameters:
    - config_file_path: Path to the .env file
    - yaml_file_path: Path to save the generated YAML file
    """
    # Read the .env file
    try:
        with open(config_file_path, "r") as file:
            env_lines = file.readlines()
    except FileNotFoundError:
        print(f"Error: The file '{config_file_path}' was not found.")
        return
 
    # Dictionary to store key-value pairs
    env_dict = {}
 
    with open(json_file, "r") as json_file:
        base_urls = json.load(json_file)
 
    # Process each line
    for line in env_lines:
        line = line.strip()
 
        # Ignore empty lines and comments
        if not line or line.startswith("#"):
            continue
 
        # Extract key-value pairs
        key, value = line.split("=", 1)
 
        # Trim spaces
        key, value = key.strip(), value.strip()
 
        if key in base_urls:
            env_dict[key] = base_urls[key]
        else:
            # Replace ${VAR} placeholders
            value = re.sub(
                r"\${(.*?)}", lambda m: base_urls.get(m.group(1), m.group(1)), value
            )
            env_dict[key] = value
 
    # Convert dictionary to YAML format
    yaml_content = yaml.dump(env_dict, default_flow_style=False, sort_keys=False)
 
    # Save YAML file
    try:
        with open(yaml_file_path, "w") as yaml_file:
            yaml_file.write(yaml_content)
        print(
            f"Conversion successful! The config.yaml file has been created at '{yaml_file_path}'."
        )
    except Exception as e:
        print(f"Error writing the YAML file: {e}")
 
 
# Example usage
if __name__ == "__main__":
    if len(sys.argv) < 4:
        raise ValueError(
            "Config File Path, Environment and URLS must be provided as a command-line argument."
        )
 
    config_file_path = sys.argv[1]  # Get the .env file path from command-line
    json_file = sys.argv[2]
    output_path = sys.argv[3]  # Get the environment parameter from command-line
 
    convert_env_to_yaml(config_file_path, json_file, output_path)
