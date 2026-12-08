from pathlib import Path

import FinanceDataReader


def test_source_does_not_use_inplace():
    # pandas 3.1 에서 inplace 키워드가 deprecated (pandas 4 에서 제거 예정)
    src = Path(FinanceDataReader.__file__).parent
    offenders = [
        f'{path.relative_to(src)}:{n}'
        for path in src.rglob('*.py')
        for n, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1)
        if 'inplace=True' in line
    ]
    assert offenders == []
