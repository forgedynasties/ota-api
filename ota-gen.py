#!/usr/bin/env python3
"""
OTA Configuration Generator for Group-based OTA System

This script generates OTA metadata from a ZIP file and provides curl commands
to update group configurations on the OTA server.

Usage:
    python ota_gen.py <path_to_zip_file> [build_id] [group_name]
    
Examples:
    python ota_gen.py update.zip v2.0.0-beta internal-beta
    python ota_gen.py update.zip v2.0.0
"""

import zipfile
import json
import os
import sys
import base64


def generate_ota_metadata(zip_path, build_id):
    """
    Extract OTA metadata from a ZIP file.
    
    Args:
        zip_path: Path to the OTA ZIP file
        build_id: Build identifier (e.g., 'v2.0.0-beta')
        
    Returns:
        Dictionary with OTA metadata or None if error
    """
    if not os.path.exists(zip_path):
        print(f"Error: File '{zip_path}' not found.")
        return None

    try:
        with zipfile.ZipFile(zip_path, 'r') as z:
            # 1. Locate payload.bin to calculate offset and size
            try:
                payload_info = z.getinfo('payload.bin')
                # Calculate the exact start of the binary data
                offset = payload_info.header_offset + len(payload_info.FileHeader())
                size = payload_info.file_size
            except KeyError:
                print("Error: ZIP does not contain 'payload.bin'. This script is for A/B (Streaming) OTAs.")
                return None

            # 2. Extract headers from payload_properties.txt
            try:
                headers_raw = z.read('payload_properties.txt').decode('utf-8')
                payload_headers = [line for line in headers_raw.splitlines() if line.strip()]
            except KeyError:
                print("Warning: 'payload_properties.txt' not found inside ZIP.")
                payload_headers = []

            # 3. Construct the metadata structure
            ota_metadata = {
                "latest_build_id": build_id,
                "update_url": f"https://ota-update-packages.s3.us-west-2.amazonaws.com/{os.path.basename(zip_path)}",
                "payload_offset": offset,
                "payload_size": size,
                "payload_headers": payload_headers
            }

            return ota_metadata

    except zipfile.BadZipFile:
        print("Error: The provided file is not a valid ZIP archive.")
        return None


def generate_curl_commands(metadata, server_ip, group_name, devices=None):
    """
    Generate curl commands for updating group configuration.
    
    Args:
        metadata: OTA metadata dictionary
        server_ip: Server IP and port (e.g., '192.168.1.100:8000')
        group_name: Name of the group to create/update
        devices: List of device serial numbers (optional)
        
    Returns:
        Dictionary with curl commands
    """
    
    # Command 1: Update existing group's OTA config
    curl_update_config = {
        "description": "Update OTA config for existing group",
        "endpoint": f"/admin/groups/{group_name}/edit",
        "method": "POST",
        "command": (
            f"curl -X POST \"http://{server_ip}/admin/ui/groups/{group_name}/edit\" \\\n"
            f"     -H \"Content-Type: application/x-www-form-urlencoded\" \\\n"
            f"     -d 'latest_build_id={metadata['latest_build_id']}' \\\n"
            f"     -d 'update_url={metadata['update_url']}' \\\n"
            f"     -d 'payload_offset={metadata['payload_offset']}' \\\n"
            f"     -d 'payload_size={metadata['payload_size']}' \\\n"
            f"     -d 'payload_headers={json.dumps(metadata['payload_headers']).replace(chr(34), chr(92)+chr(34))}'"
        )
    }
    
    # Command 2: Create/Update entire group with config and devices
    group_payload = {
        "name": group_name,
        "config": {
            "latest_build_id": metadata['latest_build_id'],
            "update_url": metadata['update_url'],
            "payload_offset": metadata['payload_offset'],
            "payload_size": metadata['payload_size'],
            "payload_headers": metadata['payload_headers'],
            "enabled": True
        },
        "allowlist": devices if devices else []
    }
    
    curl_create_group = {
        "description": "Create or update entire group with config and devices",
        "endpoint": "/admin/groups",
        "method": "POST",
        "payload": group_payload,
        "command": (
            f"curl -X POST \"http://{server_ip}/admin/groups\" \\\n"
            f"     -H \"Content-Type: application/json\" \\\n"
            f"     -d '{json.dumps(group_payload)}'"
        )
    }
    
    return {
        "update_config": curl_update_config,
        "create_group": curl_create_group,
        "metadata": metadata
    }


def print_results(results, group_name):
    """Pretty print the curl commands and metadata."""
    
    print("\n" + "="*80)
    print(f"OTA CONFIGURATION FOR GROUP: {group_name}")
    print("="*80)
    
    # Print metadata
    print("\n[OTA METADATA]")
    metadata = results['metadata']
    print(f"  Build ID:      {metadata['latest_build_id']}")
    print(f"  Update URL:    {metadata['update_url']}")
    print(f"  Payload Size:  {metadata['payload_size']} bytes")
    print(f"  Payload Offset: {metadata['payload_offset']} bytes")
    print(f"  Headers:       {len(metadata['payload_headers'])} found")
    for i, header in enumerate(metadata['payload_headers'], 1):
        print(f"    {i}. {header}")
    
    # Print curl commands
    print("\n[CURL COMMANDS]")
    
    print("\n1. UPDATE EXISTING GROUP CONFIG (if group already exists):")
    print("-" * 80)
    print(results['update_config']['command'])
    
    print("\n2. CREATE/UPDATE GROUP WITH DEVICES (full group management):")
    print("-" * 80)
    print(results['create_group']['command'])
    
    print("\n" + "="*80)
    print("JSON PAYLOAD (for reference):")
    print("="*80)
    print(json.dumps(results['create_group']['payload'], indent=2))
    print("="*80 + "\n")


if __name__ == "__main__":
    # Parse arguments
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    target_zip = sys.argv[1]
    SERVER_IP = os.getenv("OTA_SERVER", "127.0.0.1:8000")
    
    # Build ID (default: auto-generated)
    if len(sys.argv) > 2:
        DUMMY_BUILD = sys.argv[2]
    else:
        DUMMY_BUILD = f"v2.0.0-{os.path.basename(target_zip).split('.')[0]}"
    
    # Group name (default: auto-generated)
    if len(sys.argv) > 3:
        GROUP_NAME = sys.argv[3]
    else:
        GROUP_NAME = "default-group"
    
    # Optional device list (comma-separated: AIO-001,AIO-002,AIO-003)
    DEVICES = []
    if len(sys.argv) > 4:
        DEVICES = sys.argv[4].split(',')

    # Generate metadata
    print(f"Processing: {target_zip}")
    print(f"Target Server: {SERVER_IP}")
    print(f"Group Name: {GROUP_NAME}")
    print(f"Build ID: {DUMMY_BUILD}")
    
    metadata = generate_ota_metadata(target_zip, DUMMY_BUILD)
    
    if metadata:
        results = generate_curl_commands(metadata, SERVER_IP, GROUP_NAME, DEVICES)
        print_results(results, GROUP_NAME)
    else:
        sys.exit(1)
