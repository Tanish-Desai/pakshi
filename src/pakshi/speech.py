"""Retain Kokoro clips and bind measured PCM audio to a reviewed storyboard."""
import hashlib
import json
import math
from pathlib import Path
import wave

from pakshi.storyboard import check_storyboard
from pakshi.word_timing import retain_words, validate_words

RATE = 24000
VOICE = 'af_aoede'
MODEL_REVISION = 'f3ff3571791e39611d31c381e3a41a3af07b4987'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pcm(path):
    with wave.open(str(path), 'rb') as audio:
        if (audio.getnchannels(), audio.getsampwidth(), audio.getframerate(), audio.getcomptype()) != (1, 2, RATE, 'NONE'):
            raise ValueError('speech requires mono PCM16 WAV at 24000 Hz')
        data = audio.readframes(audio.getnframes())
        if not data or len(data) != audio.getnframes() * 2:
            raise ValueError('empty or truncated speech clip')
        return data


def save_pcm(path, data):
    with wave.open(str(path), 'wb') as output:
        output.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
        output.writeframes(data)


def assemble(run_dir, folder, settings):
    """Measure retained clips and join with exactly one second between them."""
    report = check_storyboard(run_dir)
    if report.get('format') != 'storyboard-v3':
        raise ValueError('speech requires storyboard-v3')
    segments, chunks, cursor = [], [], 0
    for index, line in enumerate(report['narration']):
        clip = folder / f'{line["id"]}.wav'
        data = pcm(clip)
        frames = len(data) // 2
        sentence_path = folder / f'{line["id"]}.sentences.json'
        sentence_fields = {'sentences': json.loads(sentence_path.read_text())} if sentence_path.exists() else {}
        segments.append({**line, **sentence_fields, 'audio': str(clip.relative_to(run_dir)),
                         'audio_sha256': digest(clip), 'start_sample': cursor,
                         'end_sample': cursor + frames, 'duration_seconds': frames / RATE})
        chunks.append(data)
        cursor += frames
        if index < len(report['narration']) - 1:
            chunks.append(bytes(RATE * 2))
            cursor += RATE
    combined = folder / 'narration.wav'
    save_pcm(combined, b''.join(chunks))
    result = {'format': 'pakshi-speech-v1', 'source_sha256': report['source_sha256'],
              'storyboard_sha256': report['storyboard_sha256'], 'settings': settings,
              'sample_rate': RATE, 'segment_gap_seconds': 1, 'segments': segments,
              'total_samples': cursor, 'audio': str(combined.relative_to(run_dir)),
              'audio_sha256': digest(combined)}
    path = folder / 'timing.json'
    path.write_text(json.dumps(result, indent=2) + '\n')
    return path


def validate_timing(run_dir, path):
    manifest = json.loads(path.read_text())
    report = check_storyboard(run_dir)
    if (manifest.get('source_sha256'), manifest.get('storyboard_sha256')) != (report['source_sha256'], report['storyboard_sha256']):
        raise ValueError('speech timing is stale: source/storyboard changed')
    if manifest.get('settings', {}).get('voice') != VOICE or manifest.get('settings', {}).get('speed') != 1:
        raise ValueError('speech voice/settings differ from selected af_aoede at speed 1')
    if manifest.get('sample_rate') != RATE or manifest.get('segment_gap_seconds') != 1:
        raise ValueError('invalid speech sample rate/gap')
    segments = manifest['segments']
    if len(segments) != len(report['narration']):
        raise ValueError('speech segment count differs from storyboard')
    cursor, chunks = 0, []
    def local(relative):
        candidate = (run_dir / relative).resolve()
        if not candidate.is_relative_to(run_dir.resolve()):
            raise ValueError('speech audio must be inside run directory')
        return candidate
    for index, (segment, line) in enumerate(zip(segments, report['narration'])):
        if any(segment.get(key) != value for key, value in line.items()):
            raise ValueError('speech text/order/cues differ from storyboard')
        clip = local(segment['audio'])
        data = pcm(clip)
        if segment['audio_sha256'] != digest(clip) or segment['start_sample'] != cursor or segment['end_sample'] != cursor + len(data)//2:
            raise ValueError('speech clip hash or measured timing differs')
        if segment['duration_seconds'] != len(data)/2/RATE:
            raise ValueError('speech duration differs from measured samples')
        if manifest['settings'].get('word_timing') == 'kokoro-predicted-v1':
            if not segment.get('sentences') or any('words' not in s for s in segment['sentences']):
                raise ValueError('missing retained Kokoro word timestamps')
        if 'sentences' in segment:
            check_sentences(run_dir, segment, manifest['settings']['sentence_pause_seconds'], data)
        cursor += len(data)//2
        chunks.append(data)
        if index < len(segments)-1:
            chunks.append(bytes(RATE*2)); cursor += RATE
    audio = local(manifest['audio'])
    if cursor != manifest['total_samples'] or digest(audio) != manifest['audio_sha256'] or pcm(audio) != b''.join(chunks):
        raise ValueError('combined speech differs from clips and fixed gaps')
    return manifest, audio


GPU_MEMORY_FRACTION = 0.65


def configure_cuda(torch):
    if not torch.cuda.is_available():
        raise ValueError('GPU speech synthesis requires CUDA-enabled PyTorch and an accessible NVIDIA GPU; use the CUDA speech environment inside pakshi.resources. No CPU fallback.')
    torch.cuda.set_per_process_memory_fraction(GPU_MEMORY_FRACTION)
    torch.cuda.reset_peak_memory_stats()


def synthesize(run_dir, folder, sentence_pause=0.75):
    report = check_storyboard(run_dir)
    if report.get('format') != 'storyboard-v3':
        raise ValueError('speech requires storyboard-v3')
    if not folder.resolve().is_relative_to(run_dir.resolve()):
        raise ValueError('speech output must be inside the run directory')
    if not math.isfinite(sentence_pause) or sentence_pause < 0:
        raise ValueError('sentence pause must be finite and nonnegative')
    import numpy as np
    import torch
    configure_cuda(torch)
    folder.mkdir()  # Never overwrite retained audio.
    from kokoro import KPipeline, KModel
    from huggingface_hub import hf_hub_download
    from importlib.metadata import version
    torch.set_num_threads(4)
    paths = {name: hf_hub_download('hexgrad/Kokoro-82M', name, revision=MODEL_REVISION, local_files_only=True)
             for name in ('config.json', 'kokoro-v1_0.pth', f'voices/{VOICE}.pt')}
    model = KModel(repo_id='hexgrad/Kokoro-82M', config=paths['config.json'], model=paths['kokoro-v1_0.pth']).to('cuda').eval()
    pipeline = KPipeline(lang_code='a', repo_id='hexgrad/Kokoro-82M', model=model, device='cuda')
    voice = torch.load(paths[f'voices/{VOICE}.pt'], weights_only=True, map_location='cpu')
    settings = {'engine': 'Kokoro-82M', 'kokoro_version': version('kokoro'),
                'voice': VOICE, 'language': 'a', 'speed': 1, 'device': 'cuda',
                'gpu_memory_fraction': GPU_MEMORY_FRACTION,
                'sentence_pause_seconds': sentence_pause,
                'word_timing': 'kokoro-predicted-v1',
                'model_revision': MODEL_REVISION, 'model_files': {name: digest(Path(path)) for name,path in paths.items()}}
    (folder / 'input.json').write_text(json.dumps({'settings': settings, 'storyboard_sha256': report['storyboard_sha256'], 'narration': report['narration']}, indent=2))
    import spacy
    splitter = spacy.blank('en')
    splitter.add_pipe('sentencizer')
    for line in report['narration']:
        texts = [span.text.strip() for span in splitter(line['text']).sents if span.text.strip()]
        pieces = []
        for index, text in enumerate(texts):
            outputs = list(pipeline(text, voice=voice, speed=1, split_pattern=None))
            if not outputs or any(result.audio is None for result in outputs):
                raise ValueError(f'Kokoro produced no speech for {line["id"]}')
            audio = np.concatenate([r.audio.detach().cpu().numpy() for r in outputs])
            if not np.isfinite(audio).all():
                raise ValueError('Kokoro produced nonfinite samples')
            data = (np.clip(audio, -1, 1)*32767).astype('<i2').tobytes()
            clip = folder / f'{line["id"]}.sentence-{index+1:02d}.wav'
            save_pcm(clip, data)
            pieces.append({'text': text, 'audio': str(clip.relative_to(run_dir)),
                           'audio_sha256': digest(clip), 'data': data,
                           'words': retain_words(outputs, text)})
        data, sentences = join_sentences(pieces, sentence_pause)
        save_pcm(folder / f'{line["id"]}.wav', data)
        (folder / f'{line["id"]}.sentences.json').write_text(json.dumps(sentences, indent=2))
        print(f'SPEECH {line["id"]}: {len(data)/2/RATE:.3f}s; {len(sentences)} sentences', flush=True)
    timing = assemble(run_dir, folder, settings)
    torch.cuda.synchronize()
    (folder / 'gpu-memory.json').write_text(json.dumps({
        'device': torch.cuda.get_device_name(), 'torch_version': torch.__version__,
        'peak_allocated_bytes': torch.cuda.max_memory_allocated(),
        'peak_reserved_bytes': torch.cuda.max_memory_reserved(),
        'allocator_fraction': GPU_MEMORY_FRACTION,
        'scope': 'PyTorch allocator only; CUDA context and other allocations excluded',
    }, indent=2) + '\n')
    return timing


def check_speech_log(text, manifest):
    events = [json.loads(line.removeprefix('PAKSHI_SPEECH ')) for line in text.splitlines() if line.startswith('PAKSHI_SPEECH ')]
    expected = [(event, s['id'], s[sample]/RATE) for s in manifest['segments']
                for event, sample in [('start', 'start_sample'), ('end', 'end_sample')]]
    if len(events) != len(expected):
        raise ValueError('missing or extra speech timing events')
    for actual, (event, name, seconds) in zip(events, expected):
        if actual.get('event') != event or actual.get('id') != name or abs(actual['time']-seconds) > 1/15+1e-6:
            raise ValueError('rendered speech cue differs from measured audio')


def join_sentences(pieces, pause):
    gap = round(pause * RATE)
    cursor, chunks, sentences = 0, [], []
    for index, piece in enumerate(pieces):
        data = piece['data']
        sentences.append({key: value for key,value in piece.items() if key != 'data'} |
                         {'start_sample': cursor, 'end_sample': cursor + len(data)//2})
        chunks.append(data)
        cursor += len(data)//2
        if index < len(pieces)-1:
            chunks.append(bytes(gap*2)); cursor += gap
    return b''.join(chunks), sentences


def check_sentences(run_dir, segment, pause, data):
    pieces = []
    for sentence in segment['sentences']:
        path = (run_dir / sentence['audio']).resolve()
        if not path.is_relative_to(run_dir.resolve()) or digest(path) != sentence['audio_sha256']:
            raise ValueError('sentence audio path/hash differs')
        sentence_data = pcm(path)
        if 'words' in sentence:
            validate_words(sentence['words'], sentence['text'], len(sentence_data)//2)
        pieces.append({**sentence, 'data': sentence_data})
    joined, expected = join_sentences(pieces, pause)
    if joined != data or expected != segment['sentences'] or ' '.join(s['text'] for s in expected) != segment['text']:
        raise ValueError('sentence timing/text/audio differs from beat')
