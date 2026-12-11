from emp.gpu.benchmark import run_lightweight_capability_check
from emp.gpu.detector import GpuDeviceInfo, GpuSystemReport, detect_gpu_system
from emp.gpu.selector import GpuWorkloadManager


def test_real_gpu_detection_and_onnx():
    rep = detect_gpu_system()
    assert isinstance(rep.ffmpeg_hwaccels, list)
    assert isinstance(rep.onnx_providers, list)
    assert "CPUExecutionProvider" in rep.onnx_providers
    assert len(rep.gpus) >= 1


def test_multi_gpu_policy_and_cpu_fallback():
    mgr = GpuWorkloadManager()
    mgr._report = GpuSystemReport(
        platform="win32",
        gpus=[
            GpuDeviceInfo(
                gpu_id="gpu_0", name="Intel Iris Xe Graphics", vendor="Intel",
                gpu_kind="integrated", apis=["Direct3D 11", "Intel Quick Sync"],
                supported_decoders=["d3d11va", "qsv"], supported_encoders=["h264_qsv"],
            ),
            GpuDeviceInfo(
                gpu_id="gpu_1", name="NVIDIA GeForce RTX 4070", vendor="NVIDIA",
                gpu_kind="dedicated", apis=["Direct3D 12", "CUDA / NVDEC"],
                supported_decoders=["cuda", "d3d11va"], supported_encoders=["h264_nvenc", "hevc_nvenc"],
            ),
        ],
        ffmpeg_hwaccels=["d3d11va", "cuda", "qsv"],
        ffmpeg_hw_encoders=["h264_nvenc", "hevc_nvenc", "h264_qsv"],
        onnx_providers=["DmlExecutionProvider", "CPUExecutionProvider"],
    )

    # Automatic: 1080p playback prefers integrated GPU; 4K or encode prefers dedicated GPU
    assert mgr.select_gpu("playback", 1080).gpu_id == "gpu_0"
    assert mgr.select_gpu("playback", 2160).gpu_id == "gpu_1"
    assert mgr.select_gpu("encode", 1080).gpu_id == "gpu_1"
    assert mgr.select_video_encoder("h264") == "h264_nvenc"

    # CPU-Only mode disables hardware decode/encode & GPU AI
    mgr.policy = "CPU-Only"
    assert mgr.select_gpu("playback", 2160) is None
    assert mgr.select_decoder("h264", 1080) == "software"
    assert mgr.select_video_encoder("h264") == "libx264"
    assert mgr.select_onnx_provider(lightweight=False) == "CPUExecutionProvider"

    # Lightweight AI stays on CPU even in Automatic mode
    mgr.policy = "Automatic"
    assert mgr.select_onnx_provider(lightweight=True) == "CPUExecutionProvider"
    assert mgr.select_onnx_provider(lightweight=False) == "DmlExecutionProvider"

    # Fallback logging
    mgr.record_fallback("decode", "cuda", "software", "Simulated driver reset")
    dash = mgr.get_dashboard_state()
    assert len(dash["fallbacks"]) == 1
    assert dash["fallbacks"][0]["fallbackBackend"] == "software"


def test_lightweight_capability_check():
    res = run_lightweight_capability_check()
    assert "Detected" in res.summary
    assert "ONNX:" in res.summary
