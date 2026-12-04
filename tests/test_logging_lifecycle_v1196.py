import logging
from pathlib import Path
from zipfile import ZipFile

import pytest

import main
from utils.logger import close_logging, setup_logging


def test_reconfigure_closes_previous_handlers(tmp_path):
    logger = setup_logging('first', tmp_path, console=False)
    handlers = list(logger.handlers)
    try:
        setup_logging('second', tmp_path, console=False)
        assert all(h.stream is None for h in handlers)
    finally:
        close_logging(logger)
    assert not logger.handlers


@pytest.mark.parametrize('fail', [False, True])
def test_report_closes_handlers(tmp_path, monkeypatch, fail):
    from openpyxl import Workbook

    wb = Workbook()
    wb.active.append(['Model', "Q'ty of shipment", 'Current FCD'])
    wb.active.append(['M1', 100, '2026-12-04'])
    source = tmp_path / 'NA.xlsx'
    wb.save(source)
    wb.close()
    archive = tmp_path / 'backlog.zip'
    with ZipFile(archive, 'w') as zf:
        zf.write(source, source.name)
    captured = []
    original = main.setup_logging

    def capture(*args, **kwargs):
        logger = original(*args, **kwargs)
        captured.extend(h for h in logger.handlers if isinstance(h, logging.FileHandler))
        return logger

    monkeypatch.setattr(main, 'setup_logging', capture)
    if fail:
        def fail_read(*args, **kwargs):
            raise RuntimeError('injected failure')
        monkeypatch.setattr(main, 'read_backlog_zip', fail_read)
    kwargs = dict(output_dir=tmp_path / 'outputs', log_dir=tmp_path / 'logs', validation_dir=tmp_path / 'validation')
    if fail:
        with pytest.raises(RuntimeError, match='injected failure'):
            main.generate_report(archive, '2026-12-04', **kwargs)
        assert 'RUN_FAILED' in next((tmp_path / 'logs' / 'error').glob('*.log')).read_text(encoding='utf-8')
    else:
        result = main.generate_report(archive, '2026-12-04', **kwargs)
        assert Path(result['output']).exists()
        with ZipFile(result['execution_log_bundle']) as zf:
            assert zf.testzip() is None
    assert len(captured) == 4
    assert all(h.stream is None for h in captured)
    assert not logging.getLogger('ppip').handlers
    for path in (tmp_path / 'logs').rglob('*.log'):
        path.unlink()
