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

    def end(self):
        segment = self.current
        if segment is None:
            raise ValueError('no current speech window')
        self._wait_until(segment['end_sample'] / self.sample_rate)
        print('PAKSHI_SPEECH ' + json.dumps({'event': 'end', 'id': segment['id'], 'time': self.scene.time}), flush=True)
        self.current = None
