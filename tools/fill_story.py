"""Fill missing English drafts locally with a Sugoi v4 CTranslate2 model."""
import argparse
import json
from pathlib import Path
import re
import sqlite3
import unicodedata

from expanded import TAG, compile_story_text
from story import PROJECT, OPENING


def missing():
    opening = {row['id'] for name in OPENING
               for row in json.loads((PROJECT / 'drafts' / name).read_text())['messages']}
    for path in sorted((PROJECT / 'messages').glob('*.psb.json')):
        target = PROJECT / 'story' / path.name
        document = json.loads(target.read_text()) if target.exists() else {
            'format': 1, 'script': path.stem,
            'source_sha256': json.loads((PROJECT / 'technical' / path.name).read_text())['source_sha256'],
            'messages': [],
        }
        present = {row['id'] for row in document['messages']} | opening
        pending = [row for row in json.loads(path.read_text())['messages']
                   if row['id'] not in present]
        if pending:
            yield target, document, pending


def clean(text):
    text = unicodedata.normalize('NFKC', text).translate(str.maketrans({
        '「': '"', '」': '"', '『': '"', '』': '"', '“': '"', '”': '"', '’': "'",
        '…': '...', '—': '--', '–': '-', '。': '.', '、': ',', '[': '(', ']': ')',
    })).strip(' "')
    text = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode()
    text = re.sub(r'\s+', ' ', text).strip()
    text = re.sub(r'\.{4,}', '...', text)
    text = re.sub(r'([a-z])\1{4,}', r'\1\1\1', text, flags=re.I)
    text = re.sub(r'\b(Aritsuki|Ariduki|Aruzuki)\b', 'Arizuki', text)
    text = re.sub(r'\b(Kudo|Kudou|Kuddo)\b', 'Kud', text)
    return re.sub(r'\b(Ricky|Rikki|Riiki)\b', 'Riki', text)


def fragments(text):
    return [re.sub(r'《[^》]*》', '', part.replace('｜', '')).strip() if i % 2 == 0 else part
            for i, part in enumerate(TAG.split(text))]


def caption(original, text):
    try:
        compile_story_text(original, text)
        return text
    except ValueError:
        pass
    parts = TAG.split(text)
    for i in range(0, len(parts), 2):
        parts[i] = re.sub(r'\S{33,}', lambda m: m[0][:29] + '...', parts[i])
    while True:
        candidate = ''.join(parts)
        try:
            compile_story_text(original, candidate)
            return candidate
        except ValueError:
            index = max(range(0, len(parts), 2), key=lambda n: len(parts[n].split()))
            words = parts[index].split()
            if len(words) < 2:
                raise ValueError(f'Cannot fit caption: {original!r}')
            parts[index] = ' '.join(words[:-1]).rstrip(' ,.!?;:') + '...'


def translate(keys, model, cache):
    import ctranslate2
    import sentencepiece

    model = Path(model)
    src = sentencepiece.SentencePieceProcessor(model_file=str(model / 'spm.ja.nopretok.model'))
    dst = sentencepiece.SentencePieceProcessor(model_file=str(model / 'spm.en.nopretok.model'))
    engine = ctranslate2.Translator(str(model), compute_type='int8', intra_threads=2)
    done = dict(cache.execute('SELECT source, english FROM translations'))
    todo = [(key, src.encode(key.replace('有月さん', 'Arizukiさん'), out_type=str))
            for key in keys if key not in done]
    todo.sort(key=lambda pair: len(pair[1]))
    print(f'{len(keys) - len(todo)} cached; {len(todo)} remaining', flush=True)
    for start in range(0, len(todo), 96):
        batch = todo[start:start + 96]
        results = engine.translate_batch([tokens for _, tokens in batch], beam_size=2,
                                         max_decoding_length=min(100, 9 + 3 * len(batch[-1][1])),
                                         no_repeat_ngram_size=4)
        values = [(key, clean(dst.decode(result.hypotheses[0])))
                  for (key, _), result in zip(batch, results)]
        cache.executemany('INSERT INTO translations VALUES (?, ?)', values)
        cache.commit()
        done.update(values)
        if start % 960 == 0 or start + 96 >= len(todo):
            print(f'{len(keys) - len(todo) + min(start + 96, len(todo))}/{len(keys)} saved', flush=True)
    return done


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model', type=Path)
    args = parser.parse_args()
    batches = list(missing())
    keys = dict.fromkeys(part for _, _, rows in batches for row in rows
                         for part in fragments(row['original'])[::2] if part)
    store = PROJECT / '.story-cache'
    store.mkdir(exist_ok=True)
    with sqlite3.connect(store / 'sugoi-v4.sqlite3') as cache:
        cache.execute('CREATE TABLE IF NOT EXISTS translations (source TEXT PRIMARY KEY, english TEXT NOT NULL)')
        translations = translate(keys, args.model, cache)
    for path, document, rows in batches:
        for row in rows:
            original = row['original']
            parts = fragments(original)
            empty = any(part and not translations.get(part) for part in parts[::2])
            parts[::2] = [(translations.get(part) or '...') if part else '' for part in parts[::2]]
            text = ''.join(parts)
            display = caption(original, text)
            result = {name: row[name] for name in ('id', 'speaker_original', 'original')}
            result.update(translation=text, status='machine-draft', notes='Local machine translation; review context.')
            if display != text:
                result.update(display_translation=display, notes='Review automatic display caption against full draft.')
            if empty:
                result['notes'] += ' Model returned empty text for a fragment; translate it manually.'
            document['messages'].append(result)
        document['messages'].sort(key=lambda row: int(row['id'].split(':')[-1]))
        temp = path.with_suffix('.tmp')
        temp.write_text(json.dumps(document, ensure_ascii=False, indent=2) + '\n')
        temp.replace(path)
        print(f'Saved {path}', flush=True)


if __name__ == '__main__':
    main()
