"""Run one named stage in a bounded systemd user-service cgroup (Linux)."""
import argparse
import json
from pathlib import Path
import subprocess
import time
import uuid


# MiB limits for the v1 workflow, plus a 3 GiB desktop reserve.
STAGE_MEMORY_MIB = {
    'speech_prerequisites': 1024, 'speech': 3072, 'preflight': 1024,
    'render': 2048, 'verification': 512,
}


def memory_status(memory_mib, reserve_mib=3072):
    available = available_bytes() / 1024**3
    required = (memory_mib + reserve_mib) / 1024
    return dict(available_gib=round(available, 3), budget_gib=memory_mib / 1024,
                reserve_gib=reserve_mib / 1024, required_gib=required,
                shortfall_gib=round(max(0, required - available), 3),
                ready=available >= required)


def available_bytes():
    fields = dict(line.split(':', 1) for line in Path('/proc/meminfo').read_text().splitlines())
    return int(fields['MemAvailable'].split()[0]) * 1024


def properties(unit):
    result = subprocess.run(['systemctl', '--user', 'show', unit,
                             '--property=MemoryCurrent,MemoryPeak,MemorySwapCurrent,MemorySwapPeak,MemoryMax,MemoryHigh,Result,ExecMainStatus'],
                            capture_output=True, text=True, check=True)
    return dict(line.split('=', 1) for line in result.stdout.splitlines() if '=' in line)


def run_stage(command, output, *, memory_mib=4096, reserve_mib=3072):
    if not command or memory_mib <= 0 or reserve_mib <= 0:
        raise ValueError('command and positive memory/reserve limits required')
    budget = memory_mib * 1024**2
    # Require enough headroom even if the stage consumes its entire budget.
    status = memory_status(memory_mib, reserve_mib)
    detail = (f"available {status['available_gib']:.2f} GiB, budget {status['budget_gib']:g} GiB, "
              f"reserve {status['reserve_gib']:g} GiB, required {status['required_gib']:g} GiB, "
              f"shortfall {status['shortfall_gib']:.2f} GiB")
    print('RAM guard | ' + detail, flush=True)
    if not status['ready']:
        raise ValueError('insufficient available RAM: ' + detail +
                         '. Progress is saved by the workflow. Free memory and resume this run.')
    subprocess.run(['systemctl', '--user', 'show-environment'], check=True, stdout=subprocess.DEVNULL)
    if not Path('/sys/fs/cgroup/cgroup.controllers').exists():
        raise ValueError('cgroup v2 required; refusing unbounded execution')
    unit = 'pakshi-stage-' + uuid.uuid4().hex + '.service'
    output.mkdir(parents=True, exist_ok=False)
    (output / 'stage.json').write_text(json.dumps({'unit': unit, 'command': command,
        'memory_mib': memory_mib, 'reserve_mib': reserve_mib, 'cwd': str(Path.cwd())}, indent=2))
    args = ['systemd-run', '--user', '--wait', '--pipe', '--unit='+unit,
            '--working-directory='+str(Path.cwd()), '-p', 'MemoryAccounting=yes',
            '-p', f'MemoryHigh={budget*3//4}', '-p', f'MemoryMax={budget}',
            '-p', 'MemorySwapMax=0',
            '-p', 'OOMPolicy=kill', '-p', 'KillMode=control-group', '--', *command]
    observed_peak = 0
    started = time.monotonic()
    with (output / 'process.log').open('x') as log, (output / 'memory.jsonl').open('x') as samples:
        process = subprocess.Popen(args, stdout=log, stderr=subprocess.STDOUT)
        try:
            while process.poll() is None:
                sample = properties(unit)
                # The transient unit may not have been registered on the first poll.
                if sample.get('MemoryMax') != str(budget):
                    if time.monotonic()-started > 5:
                        raise RuntimeError('service memory limit did not match requested budget')
                    time.sleep(.1)
                    continue
                for field in ('MemoryCurrent', 'MemoryPeak'):
                    if sample.get(field, '').isdigit():
                        observed_peak = max(observed_peak, int(sample[field]))
                sample.update(seconds=time.monotonic()-started, available_bytes=available_bytes())
                samples.write(json.dumps(sample)+'\n'); samples.flush()
                if sample['available_bytes'] < reserve_mib * 1024**2:
                    raise RuntimeError('desktop reserve breached; stopping entire stage')
                time.sleep(.5)
            final = properties(unit)
            final.update(returncode=process.returncode, seconds=time.monotonic()-started,
                         observed_peak_bytes=observed_peak, requested_memory_max_bytes=budget)
            (output / 'result.json').write_text(json.dumps(final, indent=2))
            return process.returncode
        finally:
            subprocess.run(['systemctl', '--user', 'stop', unit], capture_output=True)
            process.wait(timeout=15)
            subprocess.run(['systemctl', '--user', 'reset-failed', unit], capture_output=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path, help='New directory for one stage')
    parser.add_argument('--memory-mib', type=int, default=4096)
    parser.add_argument('--reserve-mib', type=int, default=3072)
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ['--'] else args.command
    try:
        raise SystemExit(run_stage(command, args.output, memory_mib=args.memory_mib, reserve_mib=args.reserve_mib))
    except (ValueError, RuntimeError, subprocess.SubprocessError) as error:
        parser.exit(1, str(error)+'\n')


if __name__ == '__main__':
    main()
