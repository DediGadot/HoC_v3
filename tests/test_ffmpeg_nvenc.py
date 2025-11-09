"""
Test FFmpeg encoding capability with GPU (NVENC) and CPU (libx264) fallback.

This script verifies that FFmpeg can encode video, preferring GPU
hardware acceleration when available, falling back to CPU encoding.
"""

import subprocess
import sys
from pathlib import Path


def check_gpu_available():
    """Check if NVIDIA GPU and drivers are available."""
    try:
        result = subprocess.run(
            ['nvidia-smi'],
            capture_output=True,
            timeout=5
        )
        return result.returncode == 0
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False


def test_encoding(encoder, preset, output_file):
    """Test video encoding with specified encoder."""
    # Generate 1-second test video with FFmpeg's testsrc
    cmd = [
        'ffmpeg',
        '-f', 'lavfi',
        '-i', 'testsrc=duration=1:size=1920x1080:rate=30',
        '-c:v', encoder,
        '-preset', preset,
        '-b:v', '5M',
        '-y',  # Overwrite output file
        str(output_file)
    ]

    print(f"Testing {encoder} encoding...")
    print(f"Command: {' '.join(cmd)}")

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=60
        )

        if result.returncode == 0:
            if output_file.exists():
                file_size = output_file.stat().st_size
                print(f"✅ {encoder} encoding successful!")
                print(f"   Output file: {output_file}")
                print(f"   File size: {file_size:,} bytes")
                return True
            else:
                print(f"❌ Encoding returned success but no output file created")
                return False
        else:
            print(f"❌ {encoder} encoding failed!")
            print(f"   Return code: {result.returncode}")
            if "Cannot load libcuda.so.1" in result.stderr:
                print(f"   Reason: GPU drivers not available")
            elif "No NVENC capable devices found" in result.stderr:
                print(f"   Reason: No NVIDIA GPU detected")
            else:
                print(f"   Error: {result.stderr[-500:]}")  # Last 500 chars
            return False

    except subprocess.TimeoutExpired:
        print(f"❌ {encoder} encoding timed out after 60 seconds")
        return False
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        return False


def main():
    """Run encoding tests with GPU fallback to CPU."""
    print("=" * 60)
    print("FFmpeg Encoding Capability Test")
    print("=" * 60)

    # Check GPU availability
    has_gpu = check_gpu_available()
    print(f"\nGPU Available: {'Yes ✅' if has_gpu else 'No ⚠️'}")

    # Try GPU encoding first if available
    if has_gpu:
        output_file = Path("test_nvenc.mp4")
        success = test_encoding("h264_nvenc", "p4", output_file)

        if success:
            output_file.unlink()  # Clean up
            print("\n" + "=" * 60)
            print("Result: GPU (NVENC) encoding works! ✅")
            print("Production mode: ENABLED")
            print("=" * 60)
            return True

        print("\nGPU encoding failed, falling back to CPU...")

    # CPU fallback
    print("\nTesting CPU encoding (libx264)...")
    output_file = Path("test_libx264.mp4")
    success = test_encoding("libx264", "medium", output_file)

    if success:
        output_file.unlink()  # Clean up
        print("\n" + "=" * 60)
        if has_gpu:
            print("Result: CPU (libx264) encoding works ✅")
            print("Note: GPU encoding failed, using CPU fallback")
            print("Development mode: ACTIVE")
        else:
            print("Result: CPU (libx264) encoding works ✅")
            print("Development mode: ACTIVE (No GPU available)")
        print("=" * 60)
        return True
    else:
        print("\n" + "=" * 60)
        print("Result: FAILED ❌")
        print("Neither GPU nor CPU encoding works")
        print("=" * 60)
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
