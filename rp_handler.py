import runpod
import json
import os
import subprocess
import time
import requests
import random
import base64

WORKSPACE = "/runpod-volume"
COMFYUI_URL = "http://127.0.0.1:8188"
WORKFLOW_DIR = os.path.join(WORKSPACE, "workflows")
OUTPUT_DIR = os.path.join(WORKSPACE, "ComfyUI", "output")


def start_comfyui():
    process = subprocess.Popen(
        ["python", "main.py", "--listen", "0.0.0.0", "--port", "8188"],
        cwd=os.path.join(WORKSPACE, "ComfyUI"),
        stdout=open(os.path.join(WORKSPACE, "comfyui.log"), "w"),
        stderr=subprocess.STDOUT,
    )
    for _ in range(60):
        try:
            r = requests.get(f"{COMFYUI_URL}/system_stats", timeout=2)
            if r.status_code == 200:
                print("ComfyUI ready")
                return process
        except Exception:
            pass
        time.sleep(2)
    raise RuntimeError("ComfyUI did not start in time")


def queue_prompt(workflow):
    r = requests.post(f"{COMFYUI_URL}/prompt", json={"prompt": workflow})
    r.raise_for_status()
    return r.json()["prompt_id"]


def wait_for_completion(prompt_id, timeout=300):
    start = time.time()
    while time.time() - start < timeout:
        r = requests.get(f"{COMFYUI_URL}/history/{prompt_id}")
        history = r.json()
        if prompt_id in history:
            return history[prompt_id]
        time.sleep(1)
    raise TimeoutError(f"Job {prompt_id} timed out after {timeout}s")


def get_image_base64(output_data):
    for node_output in output_data["outputs"].values():
        if "images" in node_output:
            for image in node_output["images"]:
                filename = image["filename"]
                subfolder = image.get("subfolder", "")
                img_path = os.path.join(OUTPUT_DIR, subfolder, filename)
                with open(img_path, "rb") as f:
                    img_b64 = base64.b64encode(f.read()).decode("utf-8")
                os.remove(img_path)
                return img_b64
    raise ValueError("No image found in output")


def handler(job):
    job_input = job["input"]

    prompt = job_input.get("prompt", "")
    workflow_name = job_input.get("workflow", "flux2_text_to_image.json")
    seed = job_input.get("seed", random.randint(0, 2**32 - 1))
    turbo = job_input.get("turbo", False)

    workflow_path = os.path.join(WORKFLOW_DIR, workflow_name)
    with open(workflow_path, "r") as f:
        workflow = json.load(f)

    workflow["98:6"]["inputs"]["text"] = prompt
    workflow["98:25"]["inputs"]["noise_seed"] = seed
    workflow["98:104"]["inputs"]["value"] = turbo

    prompt_id = queue_prompt(workflow)
    output_data = wait_for_completion(prompt_id)
    image_b64 = get_image_base64(output_data)

    return {
        "image_base64": image_b64,
        "seed": seed,
        "prompt_id": prompt_id,
    }


if __name__ == "__main__":
    start_comfyui()
    runpod.serverless.start({"handler": handler})
