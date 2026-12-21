"""posts-publish: modelos, estado en disco, lock por marca y aprobación humana (todo offline)."""
import json
import os
import time

import pytest

from seoagent.approve import approve, check_approval
from seoagent.posts_publish.models import PermanentError, RetryableError, can_move, make_job
from seoagent.posts_publish.store import LockBusy, Queue, SiteLock, mask


def test_make_job_defaults_and_id():
    j = make_job("aileverest", "mi-post", "en")
    assert (j.id, j.state, j.attempts) == ("aileverest:en:mi-post", "queued", 0)
    with pytest.raises(AttributeError):
        j.state = "ready"  # frozen


def test_transitions_are_validated():
    assert can_move("queued", "preflight")
    assert can_move("staged", "opening_pr")
    assert not can_move("queued", "pr_open")
    assert not can_move("published", "queued")
    assert can_move("failed", "queued")  # retry


def test_queue_roundtrip_and_atomic_update(tmp_path):
    q = Queue(tmp_path, "aileverest")
    j = make_job("aileverest", "a", "es")
    q.add(j)
    with pytest.raises(PermanentError):
        q.add(j)  # no duplica
    moved = q.move(j.id, "preflight")
    assert moved.state == "preflight" and q.get(j.id).state == "preflight"
    with pytest.raises(PermanentError):
        q.move(j.id, "pr_open")  # transición inválida
    assert [x.id for x in q.list()] == [j.id]
    assert not list((tmp_path / "runs" / "aileverest" / "_queue" / "jobs").glob("*.tmp"))


def test_failed_records_error_kind_and_events(tmp_path):
    q = Queue(tmp_path, "creanovas")
    j = q.add(make_job("creanovas", "x", "es"))
    q.move(j.id, "preflight")
    f = q.fail(j.id, RetryableError("push falló", code="network"))
    assert f.state == "failed" and f.error == {"kind": "retryable", "code": "network", "message": "push falló"}
    events = [json.loads(ln) for ln in q.events_path.read_text(encoding="utf-8").splitlines()]
    assert events[-1]["to"] == "failed" and events[-1]["job"] == j.id


def test_retry_resets_state_and_counts_attempts(tmp_path):
    q = Queue(tmp_path, "aileverest")
    j = q.add(make_job("aileverest", "a", "es"))
    q.move(j.id, "preflight")
    q.fail(j.id, PermanentError("falta imagen", code="images"))
    r = q.retry(j.id)
    assert r.state == "queued" and r.error is None and r.attempts == 1


def test_mask_hides_keys():
    out = mask("fallo con sk-abcdef123456 y AIzaSyABCDEF_1234567890 y tvly-abc123")
    assert "sk-abcdef" not in out and "AIzaSyABCDEF" not in out and "tvly-abc" not in out


def test_site_lock_is_exclusive_and_recovers_stale(tmp_path):
    with SiteLock(tmp_path, "aileverest", stale_s=60):
        with pytest.raises(LockBusy):
            SiteLock(tmp_path, "aileverest", stale_s=60).acquire()
        with SiteLock(tmp_path, "creanovas", stale_s=60):  # otra marca no se bloquea
            pass
    with SiteLock(tmp_path, "aileverest", stale_s=60):  # liberado al salir
        pass
    lock_file = tmp_path / "runs" / "aileverest" / "_queue" / "git.lock"
    lock_file.write_text("huérfano", encoding="utf-8")
    old = time.time() - 3600
    os.utime(lock_file, (old, old))
    with SiteLock(tmp_path, "aileverest", stale_s=60):  # lock viejo = huérfano, se recupera
        pass


def _run_with_final(tmp_path, text):
    run = tmp_path / "runs" / "aileverest" / "p"
    run.mkdir(parents=True)
    (run / "final.md").write_text(text, encoding="utf-8")
    return run


def test_approval_required_and_invalidated_by_edits(tmp_path):
    run = _run_with_final(tmp_path, "---\ntitle: T\n---\n\nHola mundo\n")
    ok, why = check_approval(tmp_path, "aileverest", "p", "es")
    assert not ok and "approve" in why
    approve(tmp_path, "aileverest", "p", "es", by="Cris")
    assert check_approval(tmp_path, "aileverest", "p", "es")[0]
    (run / "final.md").write_text("---\ntitle: T\n---\n\nHola mundo editado\n", encoding="utf-8")
    ok, why = check_approval(tmp_path, "aileverest", "p", "es")
    assert not ok and "cambió" in why


def test_approval_ignores_image_insertion(tmp_path):
    run = _run_with_final(tmp_path, "---\ntitle: T\n---\n\n## H\n\nTexto\n")
    approve(tmp_path, "aileverest", "p", "es", by="Cris")
    (run / "final.md").write_text('---\ntitle: T\ncover: "c.webp"\n---\n\n## H\n\n![alt](s1.webp)\n\nTexto\n', encoding="utf-8")
    assert check_approval(tmp_path, "aileverest", "p", "es")[0]


def test_approval_for_en_lives_in_lang_dir(tmp_path):
    en = tmp_path / "runs" / "aileverest" / "p" / "en"
    en.mkdir(parents=True)
    (en / "final.md").write_text("---\ntitle: T\n---\n\nHi\n", encoding="utf-8")
    approve(tmp_path, "aileverest", "p", "en", by="Cris")
    assert (en / "approved.json").exists() and check_approval(tmp_path, "aileverest", "p", "en")[0]
