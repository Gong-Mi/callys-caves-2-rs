"""Run standalone and linked ARMv7 texture registration checks."""
import json
from texture_info_check import check,pinned

if __name__=='__main__':
    so=pinned()
    for mode in ('creator','linked'):
        print(json.dumps(check(so,mode,{
            'stale_format':('file_create.c','out->format=t->format;', 'out->format=format;'),
            'broken_list':('file_create.c','t->previous=previous;', 't->previous=0;'),
            'mode_bit':('file_create.c','mode ? 0 : 2','mode ? 2 : 0')})))
