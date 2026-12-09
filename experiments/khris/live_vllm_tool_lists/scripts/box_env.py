"""Record the box environment for G4 (run on the box with ~/kvllm/bin/python). Prints JSON."""
import json
import os
import platform
import subprocess
import sys


def sh(cmd):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    return r.stdout.strip()


out = {"host": platform.node(), "platform": platform.platform(), "python": sys.version.split()[0]}
try:
    import torch
    import vllm
    out.update(vllm=vllm.__version__, torch=torch.__version__, cuda=torch.version.cuda)
except Exception as e:  # noqa: BLE001
    out["import_error"] = repr(e)
out["gpus"] = [x.strip() for x in sh("nvidia-smi --query-gpu=name --format=csv,noheader").splitlines() if x.strip()]
out["driver"] = sh("nvidia-smi --query-gpu=driver_version --format=csv,noheader")
out["gpu_memory"] = sh("nvidia-smi --query-gpu=memory.total --format=csv,noheader")
out["gpu_apps"] = [x for x in sh("nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv,noheader").splitlines() if x.strip()]
out["instance_type"] = sh("curl -s -m 5 -H \"X-aws-ec2-metadata-token: $(curl -s -m 5 -X PUT http://169.254.169.254/latest/api/token -H 'X-aws-ec2-metadata-token-ttl-seconds: 60')\" http://169.254.169.254/latest/meta-data/instance-type")
out["instance_life_cycle"] = sh("curl -s -m 5 -H \"X-aws-ec2-metadata-token: $(curl -s -m 5 -X PUT http://169.254.169.254/latest/api/token -H 'X-aws-ec2-metadata-token-ttl-seconds: 60')\" http://169.254.169.254/latest/meta-data/instance-life-cycle")
help_txt = sh(f"{os.path.expanduser('~/kvllm/bin/vllm')} serve --help=all 2>&1") or ""
if "--enable-prefix-caching" not in help_txt:
    help_txt = sh(f"{os.path.expanduser('~/kvllm/bin/vllm')} serve --help 2>&1")
out["serve_help_has"] = {f: (f in help_txt) for f in ["--enable-prefix-caching", "--no-enable-prefix-caching",
                                                      "--enable-prompt-tokens-details", "--disable-log-requests",
                                                      "--enable-log-requests", "--seed", "--max-model-len"]}
model = os.path.expanduser("~/kv4/.runtime/hf/models--Qwen--Qwen3-4B-Instruct-2507/snapshots/cdbee75f17c01a7cc42f958dc650907174af0554")
out["model_snapshot_files"] = sorted(os.listdir(model)) if os.path.isdir(model) else None
with open(os.path.expanduser("~/rv3/results/vllm_serve_help.txt"), "w") as fh:
    fh.write(help_txt)
print(json.dumps(out, indent=1))
