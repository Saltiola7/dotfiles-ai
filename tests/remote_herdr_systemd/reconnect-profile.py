# Appended only to the installed adapter in a disposable diagnostic container.
_original_reconnect = Native.reconnect_shared_tui


def _profile_reconnect(self, *args, **kwargs):
    totals = {}
    originals = {}
    for name in ('_binary', 'command', 'tui', 'scan', '_reconnect_client', '_reconnect_pending'):
        original = getattr(self, name)
        originals[name] = original

        def timed(*a, _name=name, _original=original, **kw):
            started = time.monotonic()
            try:
                return _original(*a, **kw)
            finally:
                count, elapsed = totals.get(_name, (0, 0.0))
                totals[_name] = (count + 1, elapsed + time.monotonic() - started)

        setattr(self, name, timed)
    started = time.monotonic()
    outcome = 'passed'
    try:
        return _original_reconnect(self, *args, **kwargs)
    except BaseException as error:
        reasons = {
            'TUI reconnect budget exhausted': 'budget',
            'native command outcome uncertain': 'command',
            'native readiness or stop proof unavailable': 'readiness',
            'TUI reconnect idle shell unavailable': 'idle-shell',
            'TUI reconnect launch boundary changed': 'launch-boundary',
            'TUI reconnect foreground client changed': 'foreground',
            'native observation or mutation uncertain': 'uncertain',
        }
        outcome = reasons.get(str(error), 'other')
        raise
    finally:
        for name, original in originals.items():
            setattr(self, name, original)
        record = [f'profile-{outcome} seconds={time.monotonic() - started:.1f}']
        for name, (count, elapsed) in totals.items():
            record.append(f'profile-{name.strip("_").replace("_", "-")}-calls-{count} seconds={elapsed:.1f}')
        (self.home / 'reconnect-profile.txt').write_text('\n'.join(record) + '\n')


Native.reconnect_shared_tui = _profile_reconnect
