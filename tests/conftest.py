"""Shared offline fixtures for the public download contract."""
import pytest


@pytest.fixture
def generated_html():
    def generate(store, session_id):
        from src.data import DataService
        from src.reporting import ReportService
        from src.schemas import TaskSpec

        source = store.root / 'KB' / 'download.csv'
        source.write_text('amount\n10\n20\n', encoding='utf-8')
        fid = next(item['file_id'] for item in store.refresh_kb() if item['name'] == source.name)
        task = TaskSpec(session_id=session_id, request='Generate an HTML report', file_ids=[fid])
        store.create_task(task)
        analysis = DataService(store).analyze(task, fid, 'aggregate', aggregations={'amount': 'mean'})
        result = ReportService(store).generate(task, [analysis.analysis_id], formats=['html'])
        assert result.status == 'completed'
        report_id, = result.report_ids
        return task.task_id, report_id, store.resolve_artifact(report_id), result.model_dump()

    return generate
