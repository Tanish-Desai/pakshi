"""Frame-aligned visual windows derived from measured speech samples."""
import json
import math


class SpeechTimeline:
    def __init__(self, scene, segments, sample_rate=24000):
        self.scene = scene
        self.segments = iter(segments)
        self.sample_rate = sample_rate
        self.current = None

    def _wait_until(self, seconds):
        target = math.ceil(seconds * self.scene.camera.frame_rate - 1e-7) / self.scene.camera.frame_rate
        if self.scene.time > target + 1e-6:
            raise ValueError('visual actions exceed measured speech window')
        if target > self.scene.time + 1e-7:
            self.scene.wait(target - self.scene.time)

    def begin(self, beat_id):
        if self.current is not None:
            raise ValueError('finish the previous speech window')
        segment = next(self.segments)
        if segment['beat_id'] != beat_id:
            raise ValueError('speech and beat order differ')
        self._wait_until(segment['start_sample'] / self.sample_rate)
        self.current = segment
        print('PAKSHI_SPEECH ' + json.dumps({'event': 'start', 'id': segment['id'], 'time': self.scene.time}), flush=True)
        return segment['duration_seconds']

    def remaining(self):
        if self.current is None:
            raise ValueError('no current speech window')
        return self.current['end_sample'] / self.sample_rate - self.scene.time

    def at(self, offset):
        """Wait until a measured beat-relative offset in seconds."""
        if self.current is None or not 0 <= offset <= self.current['duration_seconds']:
            raise ValueError('offset outside active speech window')
        self._wait_until(self.current['start_sample'] / self.sample_rate + offset)

    def hold_until_exit(self, seconds=0.5):
        """Reserve the same rounded frame count as Presentation.dismiss."""
        if not math.isfinite(seconds) or seconds <= 0 or self.current is None:
            raise ValueError('positive exit duration and active beat required')
        fps = self.scene.camera.frame_rate
        end = math.ceil(self.current['end_sample'] * fps / self.sample_rate - 1e-7)
        self._wait_until((end - math.ceil(seconds * fps)) / fps)

    def end(self):
        segment = self.current
        if segment is None:
            raise ValueError('no current speech window')
        self._wait_until(segment['end_sample'] / self.sample_rate)
        print('PAKSHI_SPEECH ' + json.dumps({'event': 'end', 'id': segment['id'], 'time': self.scene.time}), flush=True)
        self.current = None
