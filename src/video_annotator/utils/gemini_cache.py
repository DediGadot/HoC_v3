"""
Gemini API Response Cache

Purpose:
    Provides caching infrastructure for Gemini API responses to avoid redundant
    API calls during video analysis. Supports window-level caching for temporal
    analysis and full-pass caching for discovery/critique passes.

Key Features:
    - JSON file-based storage in work/cache/ directory
    - Automatic cache key generation from video hash, frames, and prompts
    - Cache statistics tracking (hits/misses)
    - Thread-safe operations

Third-Party Dependencies:
    - pydantic: Data validation for cache entries
    - loguru: Logging

Sample Input:
    cache = GeminiCache(cache_dir="work/cache", cache_type="temporal")
    cache.set(cache_key="video_abc_window_5", data={"action": "chopping"})
    result = cache.get(cache_key="video_abc_window_5")

Expected Output:
    Cache hit: Returns cached data dictionary
    Cache miss: Returns None
    Statistics: {"hits": 42, "misses": 14, "hit_rate": 0.75}
"""

import hashlib
import json
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from datetime import datetime
from loguru import logger
import filelock


class CacheStats:
    """Track cache hit/miss statistics"""

    def __init__(self):
        self.hits: int = 0
        self.misses: int = 0
        self.writes: int = 0

    def record_hit(self):
        self.hits += 1

    def record_miss(self):
        self.misses += 1

    def record_write(self):
        self.writes += 1

    def get_hit_rate(self) -> float:
        total = self.hits + self.misses
        if total == 0:
            return 0.0
        return self.hits / total

    def to_dict(self) -> Dict[str, Any]:
        return {
            "hits": self.hits,
            "misses": self.misses,
            "writes": self.writes,
            "hit_rate": self.get_hit_rate(),
            "total_requests": self.hits + self.misses
        }

    def __repr__(self) -> str:
        return (f"CacheStats(hits={self.hits}, misses={self.misses}, "
                f"writes={self.writes}, hit_rate={self.get_hit_rate():.2%})")


class GeminiCache:
    """
    JSON-based cache for Gemini API responses

    Supports both window-level caching (temporal analysis) and
    full-pass caching (discovery/critique).
    """

    def __init__(self, cache_dir: str = "work/cache", cache_type: str = "temporal", enabled: bool = True):
        """
        Initialize cache

        Args:
            cache_dir: Root directory for cache storage
            cache_type: Type of cache ("temporal", "discovery", "critique")
            enabled: Whether caching is enabled
        """
        self.enabled = enabled
        self.cache_type = cache_type
        self.cache_dir = Path(cache_dir) / cache_type
        self.stats = CacheStats()
        # Add a thread lock for thread safety
        self._lock = threading.Lock()

        if self.enabled:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            logger.info(f"Cache initialized: {self.cache_dir} (type={cache_type})")
        else:
            logger.info(f"Cache DISABLED for type={cache_type}")

    def _get_cache_path(self, cache_key: str) -> Path:
        """Get file path for cache key"""
        # Sanitize cache key for filename
        safe_key = cache_key.replace("/", "_").replace(":", "_")
        return self.cache_dir / f"{safe_key}.json"

    def get(self, cache_key: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve cached data

        Args:
            cache_key: Unique identifier for cached entry

        Returns:
            Cached data dict if found, None otherwise
        """
        if not self.enabled:
            return None

        cache_path = self._get_cache_path(cache_key)

        if not cache_path.exists():
            with self._lock:  # Thread-safe stats update
                self.stats.record_miss()
            logger.debug(f"Cache MISS: {cache_key}")
            return None

        try:
            # Use filelock to prevent race conditions during file operations
            with filelock.FileLock(str(cache_path) + ".lock"):
                with open(cache_path, 'r') as f:
                    data = json.load(f)

            with self._lock:  # Thread-safe stats update
                self.stats.record_hit()
            logger.debug(f"Cache HIT: {cache_key}")
            return data.get("data")

        except Exception as e:
            logger.error(f"Cache read error for {cache_key}: {e}")
            with self._lock:  # Thread-safe stats update
                self.stats.record_miss()
            return None

    def set(self, cache_key: str, data: Any) -> bool:
        """
        Store data in cache

        Args:
            cache_key: Unique identifier for cache entry
            data: Data to cache (must be JSON-serializable)

        Returns:
            True if successful, False otherwise
        """
        if not self.enabled:
            return False

        cache_path = self._get_cache_path(cache_key)

        try:
            # Wrap data with metadata
            cache_entry = {
                "cache_key": cache_key,
                "cache_type": self.cache_type,
                "created_at": datetime.now().isoformat(),
                "data": data
            }

            # Use filelock to prevent race conditions during file operations
            with filelock.FileLock(str(cache_path) + ".lock"):
                with open(cache_path, 'w') as f:
                    json.dump(cache_entry, f, indent=2)

            with self._lock:  # Thread-safe stats update
                self.stats.record_write()
            logger.debug(f"Cache WRITE: {cache_key}")
            return True

        except Exception as e:
            logger.error(f"Cache write error for {cache_key}: {e}")
            return False

    def clear(self) -> int:
        """
        Clear all cache entries for this cache type

        Returns:
            Number of entries cleared
        """
        if not self.enabled or not self.cache_dir.exists():
            return 0

        count = 0
        for cache_file in self.cache_dir.glob("*.json"):
            try:
                cache_file.unlink()
                count += 1
            except Exception as e:
                logger.error(f"Error deleting {cache_file}: {e}")

        logger.info(f"Cleared {count} cache entries from {self.cache_dir}")
        return count

    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        return self.stats.to_dict()

    def log_stats(self):
        """Log cache statistics"""
        stats = self.get_stats()
        logger.info(f"Cache Stats ({self.cache_type}): "
                   f"Hits={stats['hits']}, Misses={stats['misses']}, "
                   f"Hit Rate={stats['hit_rate']:.2%}")


def compute_video_hash(video_path: str) -> str:
    """
    Compute SHA256 hash of video file

    Args:
        video_path: Path to video file

    Returns:
        Hex string of SHA256 hash (first 16 chars for brevity)
    """
    if not video_path:
        raise ValueError("video_path cannot be empty")

    video_path_obj = Path(video_path)
    if not video_path_obj.exists():
        raise FileNotFoundError(f"Video not found: {video_path}")

    # Use file size + modification time as quick hash (full hash would be slow)
    stat = video_path_obj.stat()
    hash_input = f"{video_path_obj.name}_{stat.st_size}_{stat.st_mtime}"

    return hashlib.sha256(hash_input.encode()).hexdigest()[:16]


def compute_prompt_hash(prompt: str) -> str:
    """
    Compute hash of prompt text

    Args:
        prompt: Prompt template or text

    Returns:
        Hex string of SHA256 hash (first 12 chars)
    """
    if not prompt:
        raise ValueError("prompt cannot be empty")
    return hashlib.sha256(prompt.encode()).hexdigest()[:12]


def compute_cache_key(
    video_hash: str,
    identifier: str,
    prompt_hash: str,
    model_name: str = "gemini-2.0-flash",
    temperature: float = 0.5
) -> str:
    """
    Compute cache key from components

    Args:
        video_hash: Hash of video file
        identifier: Window ID (e.g., "window_5") or pass name (e.g., "pass1")
        prompt_hash: Hash of prompt template
        model_name: Name of Gemini model
        temperature: Model temperature parameter

    Returns:
        Cache key string
    """
    # Validate inputs
    if not video_hash:
        raise ValueError("video_hash cannot be empty")
    if not identifier:
        raise ValueError("identifier cannot be empty")
    if not prompt_hash:
        raise ValueError("prompt_hash cannot be empty")
    if temperature < 0 or temperature > 1.0:
        raise ValueError(f"temperature must be between 0 and 1.0, got {temperature}")

    # Create compact key
    temp_str = f"{temperature:.1f}".replace(".", "")
    model_short = model_name.replace("gemini-", "").replace(".", "")

    return f"{video_hash}_{identifier}_p{prompt_hash}_m{model_short}_t{temp_str}"


def compute_frames_hash(frame_indices: List[int]) -> str:
    """
    Compute hash of frame indices

    Args:
        frame_indices: List of frame numbers

    Returns:
        Hex string of hash (first 8 chars)
    """
    if not frame_indices:
        raise ValueError("frame_indices cannot be empty")
    if any(f < 0 for f in frame_indices):
        raise ValueError("frame indices must be non-negative")
    indices_str = ",".join(map(str, frame_indices))
    return hashlib.sha256(indices_str.encode()).hexdigest()[:8]


if __name__ == "__main__":
    """
    Validation: Test caching with real operations
    """
    import sys
    import tempfile
    from pathlib import Path

    print("=" * 60)
    print("GEMINI CACHE VALIDATION")
    print("=" * 60)

    all_validation_failures = []
    total_tests = 0

    # Create temp directory for testing
    with tempfile.TemporaryDirectory() as tmp_dir:

        # Test 1: Cache initialization
        total_tests += 1
        print("\n[Test 1] Cache initialization...")
        try:
            cache = GeminiCache(cache_dir=tmp_dir, cache_type="test", enabled=True)
            expected_dir = Path(tmp_dir) / "test"
            if not expected_dir.exists():
                all_validation_failures.append("Test 1: Cache directory not created")
            else:
                print("  ✓ Cache directory created successfully")
        except Exception as e:
            all_validation_failures.append(f"Test 1: Initialization failed: {e}")

        # Test 2: Cache miss on first access
        total_tests += 1
        print("\n[Test 2] Cache miss on first access...")
        result = cache.get("nonexistent_key")
        if result is not None:
            all_validation_failures.append(f"Test 2: Expected None, got {result}")
        elif cache.stats.misses != 1:
            all_validation_failures.append(f"Test 2: Expected 1 miss, got {cache.stats.misses}")
        else:
            print(f"  ✓ Cache miss recorded correctly (misses={cache.stats.misses})")

        # Test 3: Cache write
        total_tests += 1
        print("\n[Test 3] Cache write...")
        test_data = {"action": "chopping", "skill_level": 2, "frames": [10, 11, 12]}
        success = cache.set("test_key_1", test_data)
        if not success:
            all_validation_failures.append("Test 3: Cache write returned False")
        elif cache.stats.writes != 1:
            all_validation_failures.append(f"Test 3: Expected 1 write, got {cache.stats.writes}")
        else:
            print(f"  ✓ Cache write successful (writes={cache.stats.writes})")

        # Test 4: Cache hit on second access
        total_tests += 1
        print("\n[Test 4] Cache hit on second access...")
        result = cache.get("test_key_1")
        if result is None:
            all_validation_failures.append("Test 4: Cache hit returned None")
        elif result != test_data:
            all_validation_failures.append(f"Test 4: Expected {test_data}, got {result}")
        elif cache.stats.hits != 1:
            all_validation_failures.append(f"Test 4: Expected 1 hit, got {cache.stats.hits}")
        else:
            print(f"  ✓ Cache hit successful (hits={cache.stats.hits})")
            print(f"  ✓ Data matches: {result}")

        # Test 5: Multiple cache operations
        total_tests += 1
        print("\n[Test 5] Multiple cache operations...")
        cache.set("key_2", {"value": "test2"})
        cache.set("key_3", {"value": "test3"})
        cache.get("key_2")  # hit
        cache.get("key_3")  # hit
        cache.get("key_nonexistent")  # miss

        expected_hits = 3  # 1 from test 4 + 2 new
        expected_misses = 2  # 1 from test 2 + 1 new
        expected_writes = 3  # 1 from test 3 + 2 new

        if cache.stats.hits != expected_hits:
            all_validation_failures.append(f"Test 5: Expected {expected_hits} hits, got {cache.stats.hits}")
        elif cache.stats.misses != expected_misses:
            all_validation_failures.append(f"Test 5: Expected {expected_misses} misses, got {cache.stats.misses}")
        elif cache.stats.writes != expected_writes:
            all_validation_failures.append(f"Test 5: Expected {expected_writes} writes, got {cache.stats.writes}")
        else:
            print(f"  ✓ Stats tracking correct: {cache.stats}")

        # Test 6: Hit rate calculation
        total_tests += 1
        print("\n[Test 6] Hit rate calculation...")
        hit_rate = cache.stats.get_hit_rate()
        expected_rate = 3 / 5  # 3 hits, 2 misses
        if abs(hit_rate - expected_rate) > 0.01:
            all_validation_failures.append(f"Test 6: Expected hit rate {expected_rate:.2f}, got {hit_rate:.2f}")
        else:
            print(f"  ✓ Hit rate correct: {hit_rate:.2%}")

        # Test 7: Cache key computation
        total_tests += 1
        print("\n[Test 7] Cache key computation...")
        video_hash = "abc123def456"
        prompt_hash = "xyz789"
        cache_key = compute_cache_key(video_hash, "window_5", prompt_hash)

        if not cache_key.startswith(video_hash):
            all_validation_failures.append(f"Test 7: Cache key should start with video hash")
        elif "window_5" not in cache_key:
            all_validation_failures.append(f"Test 7: Cache key should contain identifier")
        elif prompt_hash not in cache_key:
            all_validation_failures.append(f"Test 7: Cache key should contain prompt hash")
        else:
            print(f"  ✓ Cache key format correct: {cache_key}")

        # Test 8: Cache clear
        total_tests += 1
        print("\n[Test 8] Cache clear...")
        cleared_count = cache.clear()
        if cleared_count != 3:  # key_1, key_2, key_3
            all_validation_failures.append(f"Test 8: Expected 3 entries cleared, got {cleared_count}")
        else:
            print(f"  ✓ Cache cleared: {cleared_count} entries removed")

        # Test 9: Disabled cache
        total_tests += 1
        print("\n[Test 9] Disabled cache...")
        disabled_cache = GeminiCache(cache_dir=tmp_dir, cache_type="disabled", enabled=False)
        disabled_cache.set("key", {"data": "test"})
        result = disabled_cache.get("key")
        if result is not None:
            all_validation_failures.append(f"Test 9: Disabled cache should return None, got {result}")
        else:
            print("  ✓ Disabled cache returns None correctly")

        # Test 10: Video hash computation
        total_tests += 1
        print("\n[Test 10] Video hash computation...")
        # Create a temporary test file
        test_file = Path(tmp_dir) / "test_video.mp4"
        test_file.write_text("fake video content")

        try:
            video_hash = compute_video_hash(str(test_file))
            if len(video_hash) != 16:
                all_validation_failures.append(f"Test 10: Video hash should be 16 chars, got {len(video_hash)}")
            else:
                print(f"  ✓ Video hash computed: {video_hash}")
        except Exception as e:
            all_validation_failures.append(f"Test 10: Video hash computation failed: {e}")

    # Final validation result
    print("\n" + "=" * 60)
    if all_validation_failures:
        print(f"❌ VALIDATION FAILED - {len(all_validation_failures)} of {total_tests} tests failed:")
        for failure in all_validation_failures:
            print(f"  - {failure}")
        sys.exit(1)
    else:
        print(f"✅ VALIDATION PASSED - All {total_tests} tests produced expected results")
        print("GeminiCache is validated and ready for integration")
        sys.exit(0)
