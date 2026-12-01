import datetime
import json

import pytest

from ynote.storage import (
    UnreadableNotesError, back_up_daily, kept_copies, load_notes, save_notes,
    set_aside,
)


def test_load_notes_returns_none_for_missing_file(tmp_path):
    assert load_notes(tmp_path / 'missing.json') is None


def test_load_notes_rejects_invalid_json(tmp_path):
    notes_file = tmp_path / 'notes.json'
    notes_file.write_text('[{"id": "a"}],')

    with pytest.raises(UnreadableNotesError):
        load_notes(notes_file)


def test_load_notes_rejects_json_that_is_not_a_list_of_notes(tmp_path):
    notes_file = tmp_path / 'notes.json'
    for content in ('{"id": "a"}', '["a"]'):
        notes_file.write_text(content)
        with pytest.raises(UnreadableNotesError):
            load_notes(notes_file)


def test_load_notes_accepts_an_empty_list(tmp_path):
    notes_file = tmp_path / 'notes.json'
    notes_file.write_text('[]')

    assert load_notes(notes_file) == []


def test_set_aside_keeps_the_damaged_file_under_a_timestamped_name(tmp_path):
    notes_file = tmp_path / 'notes.json'
    notes_file.write_text('damaged')

    kept = set_aside(notes_file, now=datetime.datetime(2026, 11, 17, 15, 30, 12))

    assert kept == str(tmp_path / 'notes.json.broken-20261117-153012')
    assert not notes_file.exists()
    assert (tmp_path / 'notes.json.broken-20261117-153012').read_text() == 'damaged'


def test_save_notes_writes_json_and_replaces_temp_file(tmp_path):
    notes_file = tmp_path / 'notes.json'
    data = [{'id': 'note-1', 'title': 'Build log', 'images': []}]

    save_notes(data, notes_file)

    assert json.loads(notes_file.read_text()) == data
    assert not notes_file.with_name(notes_file.name + '.tmp').exists()


def test_saved_notes_keep_korean_as_it_is_and_a_range_on_one_line(tmp_path):
    notes_file = tmp_path / 'notes.json'
    # Text that looks like a list of numbers is left as it is.
    text = '한글 [ 1, 2 ] [  3,  4 ]\n"quoted"'
    data = [{'text': text, 'bold_ranges': [[0, 2], [10, 12]],
             'x': -3, 'tables': [{'offset': 5, 'rows': [[{'text': '셀'}]]}]}]

    save_notes(data, notes_file)

    saved = notes_file.read_text(encoding='utf-8')
    assert json.loads(saved) == data
    assert '한글' in saved and '\\u' not in saved
    assert '      [0, 2],\n      [10, 12]\n' in saved
    assert load_notes(notes_file) == data



def test_back_up_copies_the_file_next_to_it_and_replaces_an_old_copy(tmp_path):
    from ynote.storage import back_up

    notes = tmp_path / 'notes.json'
    notes.write_text('[{"id": "new"}]')
    (tmp_path / 'notes.json.bak').write_text('[{"id": "old"}]')

    kept = back_up(notes)

    assert kept == str(tmp_path / 'notes.json.bak')
    assert (tmp_path / 'notes.json.bak').read_text() == '[{"id": "new"}]'
    assert notes.read_text() == '[{"id": "new"}]'
    assert not (tmp_path / 'notes.json.bak.tmp').exists()


def test_back_up_daily_keeps_one_copy_a_day_and_the_newest_seven(tmp_path):
    notes = tmp_path / 'notes.json'
    folder = tmp_path / 'backups'
    for day in range(1, 11):
        notes.write_text(f'[{day}]')
        assert back_up_daily(notes, folder, 7, datetime.date(2026, 12, day))
    notes.write_text('[99]')
    assert back_up_daily(notes, folder, 7, datetime.date(2026, 12, 10)) is None
    names = sorted(p.name for p in folder.iterdir())
    assert names == [f'notes-2026-12-{d:02}.json' for d in range(4, 11)]
    assert (folder / 'notes-2026-12-10.json').read_text() == '[10]'


def test_kept_copies_are_the_bak_the_files_set_aside_and_the_backups(tmp_path):
    notes = tmp_path / 'notes.json'
    folder = tmp_path / 'backups'
    folder.mkdir()
    for name in ('notes.json', 'notes.json.bak', 'notes.json.broken-20261117-153012',
                 'backups/notes-2026-12-01.json', 'backups/notes-format-1.json',
                 'backups/notes-2026-12-02.json.tmp'):
        (tmp_path / name).write_text('[]')

    assert kept_copies(notes, folder) == [
        str(tmp_path / n) for n in ('notes.json.bak', 'notes.json.broken-20261117-153012',
                                    'backups/notes-2026-12-01.json', 'backups/notes-format-1.json')]
    assert kept_copies(notes, tmp_path / 'missing') == [
        str(tmp_path / n) for n in ('notes.json.bak', 'notes.json.broken-20261117-153012')]
