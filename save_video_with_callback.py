import os
import sys
import json

sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "comfy"))

import folder_paths

class SaveVideoWithCallback:
    def __init__(self):
        self.output_dir = folder_paths.get_output_directory()
        self.type = "output"

    @classmethod
    def INPUT_TYPES(s):
        return {
            "required": {
                "filenames": ("VHS_FILENAMES", {"tooltip": "The video filenames from Video Combine node"}),
            },
            "optional": {
                "filename_prefix": (
                    "STRING",
                    {
                        "default": "video",
                        "tooltip": "Optional prefix to filter specific videos",
                    },
                ),
            },
            "hidden": {"prompt": "PROMPT", "extra_pnginfo": "EXTRA_PNGINFO"},
        }

    RETURN_TYPES = ()
    FUNCTION = "save_video_with_callback"

    OUTPUT_NODE = True

    CATEGORY = "video"
    DESCRIPTION = "Triggers webhook callback when video is saved by Video Combine node."

    def save_video_with_callback(
        self, filenames, filename_prefix="video", prompt=None, extra_pnginfo=None
    ):
        print("============= Save Video With Callback =============")
        print(f"Received filenames: {filenames}")
        print(f"extra_pnginfo type: {type(extra_pnginfo)}")
        print(f"extra_pnginfo content: {extra_pnginfo}")

        results = []
        video_files = []

        if isinstance(filenames, tuple) and len(filenames) == 2:
            success, file_list = filenames
            print(f"VHS_FILENAMES format detected: success={success}")
            if isinstance(file_list, list):
                for file_path in file_list:
                    if isinstance(file_path, str):
                        video_files.append(file_path)
        elif isinstance(filenames, list):
            for item in filenames:
                if isinstance(item, str):
                    video_files.append(item)
                elif isinstance(item, dict):
                    video_files.append(item.get("filename", ""))
        elif isinstance(filenames, str):
            video_files.append(filenames)

        print(f"Extracted video file paths: {video_files}")

        for file_path in video_files:
            if isinstance(file_path, dict):
                full_path = file_path.get("filename", "")
                filename = os.path.basename(full_path)
                subfolder = file_path.get("subfolder", "")
                file_type = file_path.get("type", "output")
            else:
                full_path = file_path
                filename = os.path.basename(full_path)

                output_dir = folder_paths.get_output_directory()
                if full_path.startswith(output_dir):
                    relative_path = os.path.relpath(full_path, output_dir)
                    if os.path.dirname(relative_path):
                        subfolder = os.path.dirname(relative_path)
                    else:
                        subfolder = ""
                else:
                    subfolder = ""
                file_type = "output"

            if not any(filename.lower().endswith(ext) for ext in ['.mp4', '.webm', '.avi', '.mov', '.mkv', '.gif']):
                print(f"Skipping non-video file: {filename}")
                continue

            if not os.path.exists(full_path):
                print(f"WARNING: Video file not found at {full_path}")
                continue

            file_size = os.path.getsize(full_path)
            print(f"Video file found: {full_path}")
            print(f"  - Filename: {filename}")
            print(f"  - Subfolder: {subfolder}")
            print(f"  - Type: {file_type}")
            print(f"  - Size: {file_size} bytes")

            results.append({
                "filename": filename,
                "subfolder": subfolder,
                "type": file_type
            })

            # Extract callback data from extra_pnginfo
            # ComfyUI passes extra_pnginfo as a dict from extra_data.extra_pnginfo
            callback_data = None

            if extra_pnginfo:
                print("DEBUG: Searching for callback_data in extra_pnginfo...")

                # Check if callback_data is directly in extra_pnginfo
                if isinstance(extra_pnginfo, dict) and "callback_data" in extra_pnginfo:
                    callback_data = extra_pnginfo.get("callback_data")
                    print(f"✓ Found callback_data directly in extra_pnginfo")

                # Check if extra_pnginfo contains the data in a different structure
                elif isinstance(extra_pnginfo, dict):
                    print(f"DEBUG: extra_pnginfo keys: {list(extra_pnginfo.keys())}")
                    # Sometimes ComfyUI might wrap it differently
                    for key, value in extra_pnginfo.items():
                        print(f"DEBUG: Checking key '{key}': type={type(value)}")
                        if isinstance(value, dict) and "callback_data" in value:
                            callback_data = value.get("callback_data")
                            print(f"✓ Found callback_data nested under key '{key}'")
                            break
                        elif isinstance(value, str):
                            # Sometimes callback_data might be JSON-encoded as a string
                            try:
                                parsed = json.loads(value)
                                if isinstance(parsed, dict) and "callback_data" in parsed:
                                    callback_data = parsed["callback_data"]
                                    print(f"✓ Found callback_data in JSON-encoded string under key '{key}'")
                                    break
                                elif isinstance(parsed, dict) and "callback_url" in parsed:
                                    # The value itself might be the callback_data
                                    callback_data = parsed
                                    print(f"✓ Found callback_data as JSON-encoded string under key '{key}'")
                                    break
                            except:
                                pass

            if callback_data:
                print(f"✓ Callback data found: {callback_data}")

                try:
                    import requests

                    webhook_url = callback_data.get("callback_url")
                    if not webhook_url:
                        print("ERROR: No callback_url in callback_data")
                        continue

                    print(f"Sending webhook to: {webhook_url}")

                    webhook_data = {
                        "filename": filename,
                        "full_path": full_path,
                        "type": file_type,
                        "subfolder": subfolder,
                        "media_type": "video",
                        "file_size": file_size,
                        "callback_data": callback_data,
                    }

                    print(f"Webhook payload: {json.dumps(webhook_data, indent=2)}")

                    response = requests.post(
                        webhook_url,
                        json=webhook_data,
                        timeout=30
                    )

                    print(f"Webhook response status: {response.status_code}")
                    print(f"Webhook response: {response.text}")

                    if response.status_code == 200:
                        print("✓ Webhook sent successfully!")
                    else:
                        print(f"✗ Webhook failed with status {response.status_code}")

                except ImportError:
                    print("ERROR: 'requests' library not found. Install with: pip install requests")
                except Exception as e:
                    print(f"ERROR: Failed to send webhook: {str(e)}")
                    import traceback
                    traceback.print_exc()
            else:
                print("✗ No callback_data found in extra_pnginfo - skipping webhook")
                if extra_pnginfo:
                    print(f"DEBUG: extra_pnginfo structure: {json.dumps(extra_pnginfo, indent=2, default=str)}")

        print("============= Save Video With Callback Complete =============")

        return {"ui": {"videos": results}}


NODE_CLASS_MAPPINGS = {
    "SaveVideoWithCallback": SaveVideoWithCallback
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "SaveVideoWithCallback": "Save Video With Callback"
}
