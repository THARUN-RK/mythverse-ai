"""FFmpeg Editing Agent for assembling Veo clips, narration, music, and subtitles."""

from __future__ import annotations

import json
import logging
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from app.models.enums import VideoFormat

logger = logging.getLogger(__name__)


class FFmpegRenderError(Exception):
    """Raised when FFmpeg or FFprobe is missing or fails to assemble a video."""


@dataclass(frozen=True)
class RenderOutputMetadata:
    output_path: Path
    duration_seconds: float
    resolution: str


class FFmpegEditingService:
    """Assembles scene video clips, narration audio, BGM, and SRT subtitles using FFmpeg."""

    @staticmethod
    def is_available() -> bool:
        return bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))

    @staticmethod
    def target_dimensions(video_format: VideoFormat) -> tuple[int, int]:
        if video_format == VideoFormat.YOUTUBE_SHORTS_9_16:
            return 1080, 1920
        return 1920, 1080

    @staticmethod
    def _escape_concat_path(path: Path) -> str:
        return path.as_posix().replace("'", "'\\''")

    @staticmethod
    def _escape_filter_path(path: Path) -> str:
        return path.as_posix().replace(":", "\\:").replace("'", "'\\''")

    @staticmethod
    def _run_cmd(cmd: list[str], *, step_name: str) -> subprocess.CompletedProcess[str]:
        proc = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            logger.error("FFmpeg %s failed (%s): %s", step_name, proc.returncode, proc.stderr[-800:])
            raise FFmpegRenderError(f"FFmpeg {step_name} failed: {proc.stderr[-300:].strip()}")
        return proc

    def probe_video(self, video_path: Path) -> tuple[float, str]:
        """Inspect rendered video duration and resolution via ffprobe."""
        ffprobe_bin = shutil.which("ffprobe")
        if not ffprobe_bin:
            raise FFmpegRenderError("ffprobe binary not found on PATH.")

        proc = self._run_cmd(
            [
                ffprobe_bin,
                "-v",
                "quiet",
                "-print_format",
                "json",
                "-show_format",
                "-show_streams",
                str(video_path),
            ],
            step_name="probe",
        )
        data = json.loads(proc.stdout or "{}")
        duration = float(data.get("format", {}).get("duration") or 0.0)
        width, height = 0, 0
        for stream in data.get("streams", []):
            if stream.get("codec_type") == "video":
                width = int(stream.get("width") or 0)
                height = int(stream.get("height") or 0)
                break
        resolution = f"{width}x{height}" if width and height else "unknown"
        return round(duration, 2), resolution

    def assemble_video(
        self,
        *,
        clip_paths: list[Path],
        output_path: Path,
        video_format: VideoFormat,
        narration_paths: list[Path] | None = None,
        bgm_path: Path | None = None,
        bgm_volume: float = 0.18,
        subtitle_path: Path | None = None,
        work_dir: Path | None = None,
    ) -> RenderOutputMetadata:
        """Concatenate clips, mix narration & BGM, apply subtitles, and encode MP4."""
        ffmpeg_bin = shutil.which("ffmpeg")
        if not ffmpeg_bin:
            raise FFmpegRenderError("ffmpeg binary is not installed in this environment.")
        if not clip_paths:
            raise FFmpegRenderError("At least one scene video clip is required for assembly.")

        tmp_dir = work_dir or output_path.parent
        width, height = self.target_dimensions(video_format)

        # 1. Normalize & concatenate video clips cleanly to a unified silent video stream.
        concat_video = tmp_dir / "concat_video.mp4"
        if len(clip_paths) == 1:
            self._run_cmd(
                [
                    ffmpeg_bin,
                    "-y",
                    "-i",
                    str(clip_paths[0]),
                    "-vf",
                    (
                        f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
                        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30"
                    ),
                    "-an",
                    "-c:v",
                    "libx264",
                    "-pix_fmt",
                    "yuv420p",
                    str(concat_video),
                ],
                step_name="normalize_single_clip",
            )
        else:
            normalized_clips: list[Path] = []
            for idx, clip in enumerate(clip_paths):
                norm = tmp_dir / f"norm_{idx}.mp4"
                self._run_cmd(
                    [
                        ffmpeg_bin,
                        "-y",
                        "-i",
                        str(clip),
                        "-vf",
                        (
                            f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
                            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30"
                        ),
                        "-an",
                        "-c:v",
                        "libx264",
                        "-pix_fmt",
                        "yuv420p",
                        str(norm),
                    ],
                    step_name=f"normalize_clip_{idx}",
                )
                normalized_clips.append(norm)

            concat_list_file = tmp_dir / "clips.txt"
            concat_list_file.write_text(
                "\n".join(f"file '{self._escape_concat_path(p)}'" for p in normalized_clips),
                encoding="utf-8",
            )
            self._run_cmd(
                [
                    ffmpeg_bin,
                    "-y",
                    "-f",
                    "concat",
                    "-safe",
                    "0",
                    "-i",
                    str(concat_list_file),
                    "-c:v",
                    "libx264",
                    "-pix_fmt",
                    "yuv420p",
                    str(concat_video),
                ],
                step_name="concat_clips",
            )

        # 2. Concatenate narration tracks if provided.
        merged_narration: Path | None = None
        valid_narrations = [p for p in (narration_paths or []) if p.exists()]
        if len(valid_narrations) == 1:
            merged_narration = valid_narrations[0]
        elif len(valid_narrations) > 1:
            merged_narration = tmp_dir / "merged_narration.wav"
            narr_list = tmp_dir / "narrations.txt"
            narr_list.write_text(
                "\n".join(f"file '{self._escape_concat_path(p)}'" for p in valid_narrations),
                encoding="utf-8",
            )
            self._run_cmd(
                [
                    ffmpeg_bin,
                    "-y",
                    "-f",
                    "concat",
                    "-safe",
                    "0",
                    "-i",
                    str(narr_list),
                    "-c:a",
                    "pcm_s16le",
                    str(merged_narration),
                ],
                step_name="concat_narration",
            )

        # 3. Compose video + audio + optional BGM + optional subtitles.
        cmd: list[str] = [ffmpeg_bin, "-y", "-i", str(concat_video)]
        audio_inputs = 0
        narration_idx: int | None = None
        bgm_idx: int | None = None

        if merged_narration is not None:
            audio_inputs += 1
            narration_idx = audio_inputs
            cmd.extend(["-i", str(merged_narration)])

        if bgm_path is not None and bgm_path.exists():
            audio_inputs += 1
            bgm_idx = audio_inputs
            cmd.extend(["-stream_loop", "-1", "-i", str(bgm_path)])

        filter_complex_parts: list[str] = []
        audio_map: str | None = None
        if narration_idx is not None and bgm_idx is not None:
            filter_complex_parts.append(
                f"[{bgm_idx}:a]volume={bgm_volume:.2f}[bgm];"
                f"[{narration_idx}:a][bgm]amix=inputs=2:duration=first:dropout_transition=2[aout]"
            )
            audio_map = "[aout]"
        elif narration_idx is not None:
            audio_map = f"{narration_idx}:a"
        elif bgm_idx is not None:
            filter_complex_parts.append(f"[{bgm_idx}:a]volume={bgm_volume:.2f}[aout]")
            audio_map = "[aout]"

        # Burn subtitles directly with FFmpeg subtitles filter when SRT file is provided.
        video_map = "0:v"
        if subtitle_path is not None and subtitle_path.exists():
            escaped_srt = self._escape_filter_path(subtitle_path)
            filter_complex_parts.append(
                f"[0:v]subtitles='{escaped_srt}':force_style='FontSize=18,PrimaryColour=&H00EBF2F5,OutlineColour=&H00060911,Outline=2'[vout]"
            )
            video_map = "[vout]"

        if filter_complex_parts:
            cmd.extend(["-filter_complex", ";".join(filter_complex_parts)])

        cmd.extend(["-map", video_map])
        if audio_map:
            cmd.extend(["-map", audio_map, "-c:a", "aac", "-shortest"])

        cmd.extend(["-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output_path)])
        self._run_cmd(cmd, step_name="final_assemble")

        duration, resolution = self.probe_video(output_path)
        return RenderOutputMetadata(
            output_path=output_path,
            duration_seconds=duration,
            resolution=resolution,
        )
