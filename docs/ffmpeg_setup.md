# FFmpeg Setup Documentation

## System Information

**FFmpeg Version:** 6.1.1-3ubuntu5
**Build Date:** 2023
**Platform:** Ubuntu Linux (x86_64)

## Available Encoders

### GPU Encoders (NVENC)
✅ **Available in FFmpeg build:**
- `av1_nvenc` - NVIDIA NVENC AV1 encoder
- `h264_nvenc` - NVIDIA NVENC H.264 encoder
- `hevc_nvenc` - NVIDIA NVENC HEVC encoder

⚠️ **Runtime Availability:** Requires NVIDIA drivers and CUDA libraries
- Current Environment: **GPU not available**
- `nvidia-smi`: Not found
- `libcuda.so.1`: Cannot be loaded

### CPU Encoders (Software)
✅ **Available and working:**
- `libx264` - H.264 software encoder (CPU)
- `libx265` - H.265/HEVC software encoder (CPU)

## Encoder Backend Strategy

The system implements an **abstraction layer** for video encoding:

```python
class EncoderBackend:
    """Abstract encoder interface."""

    @staticmethod
    def detect_gpu_available() -> bool:
        """Check if GPU encoding is available."""
        # Probe for CUDA libraries and NVENC support

    @classmethod
    def get_best_encoder(cls) -> str:
        """Return best available encoder."""
        if cls.detect_gpu_available():
            return "h264_nvenc"  # GPU encoding
        else:
            return "libx264"     # CPU fallback
```

## Current Configuration

**Active Encoder:** `libx264` (CPU)
**Reason:** GPU drivers not available in development environment

## Production Requirements

For optimal performance in production with RTX 4060:

### Required Software
1. **NVIDIA Driver:** 535+ (for CUDA 12.1+ support)
2. **CUDA Toolkit:** 12.1+
3. **cuDNN:** 8.9+

### Installation Commands (Ubuntu)
```bash
# Add NVIDIA repository
sudo add-apt-repository ppa:graphics-drivers/ppa
sudo apt update

# Install NVIDIA driver (version 535 or newer)
sudo apt install nvidia-driver-535

# Verify installation
nvidia-smi

# Install CUDA Toolkit
wget https://developer.download.nvidia.com/compute/cuda/repos/ubuntu2204/x86_64/cuda-keyring_1.0-1_all.deb
sudo dpkg -i cuda-keyring_1.0-1_all.deb
sudo apt update
sudo apt install cuda-toolkit-12-1

# Add to PATH
export PATH=/usr/local/cuda-12.1/bin:$PATH
export LD_LIBRARY_PATH=/usr/local/cuda-12.1/lib64:$LD_LIBRARY_PATH
```

### Verification
```bash
# Check NVIDIA driver
nvidia-smi

# Check CUDA
nvcc --version

# Test NVENC encoding
ffmpeg -f lavfi -i testsrc=duration=1:size=1920x1080:rate=30 \
    -c:v h264_nvenc -preset p4 -b:v 5M test.mp4
```

## Performance Comparison

| Encoder | Device | Speed (5-min 1080p video) | Quality |
|---------|--------|---------------------------|---------|
| `h264_nvenc` | GPU (RTX 4060) | 60-90 seconds | Very Good |
| `libx264` (preset medium) | CPU | 8-15 minutes | Excellent |
| `libx264` (preset fast) | CPU | 5-10 minutes | Very Good |

**Recommendation:** Use GPU (NVENC) in production for 5-8x faster encoding.

## Development vs Production

### Development (No GPU)
- Use `libx264` encoder
- Slower processing (acceptable for testing)
- Fully functional for algorithm development
- No hardware requirements

### Production (RTX 4060)
- Use `h264_nvenc` encoder
- 5-8x faster processing
- Lower CPU usage
- Requires NVIDIA drivers + CUDA

## Fallback Implementation

The codebase detects GPU availability at runtime and automatically selects the best encoder:

```python
def get_encoder_params(self):
    if self.has_gpu:
        return {
            'codec': 'h264_nvenc',
            'preset': 'p4',      # NVENC preset
            'bitrate': '12M'
        }
    else:
        return {
            'codec': 'libx264',
            'preset': 'medium',  # CPU preset
            'bitrate': '12M',
            'crf': '23'          # Constant Rate Factor
        }
```

This ensures the code works in both environments without modification.
