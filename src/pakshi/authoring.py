"""Current user-selected policy for all future workflow authoring calls."""
MODEL = 'gpt-6-luna'
CREATION_EFFORT = 'high'
REVISION_EFFORT = 'medium'


def effort_for(previous_attempts):
    return REVISION_EFFORT if previous_attempts > 0 else CREATION_EFFORT
