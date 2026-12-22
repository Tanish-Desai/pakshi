"""Current user-selected policy for all future workflow authoring calls."""
DEFAULT_CODEX = 'gpt-6.1-sol'
EFFORTS = ('none', 'minimal', 'low', 'medium', 'high', 'xhigh', 'max', 'ultra', 'persistent')
MODEL = 'gpt-6-luna'
CREATION_EFFORT = 'high'
REVISION_EFFORT = 'medium'


def effort_for(previous_attempts):
    return REVISION_EFFORT if previous_attempts > 0 else CREATION_EFFORT
