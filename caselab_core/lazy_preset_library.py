from __future__ import annotations
import json
from collections.abc import MutableMapping, Iterator
from pathlib import Path
from typing import Any

class LazyPresetLibrary(MutableMapping):
    """Mapping zgodny ze słownikiem, ale definicje presetów ładuje kategoriami na żądanie."""
    def __init__(self, root: Path):
        self.root=Path(root)
        self.index_path=self.root/'index.json'
        self._index=None
        self._loaded_files={}
        self._overrides={}
        self._deleted=set()
        self.stats={'index_loads':0,'file_loads':0,'cache_hits':0}
    def _ensure_index(self):
        if self._index is None:
            raw=json.loads(self.index_path.read_text(encoding='utf-8-sig'))
            if not isinstance(raw,dict) or not isinstance(raw.get('presets'),dict):
                raise ValueError('Niepoprawny indeks presetów')
            self._index=raw
            self.stats['index_loads']+=1
        return self._index
    def _load_file(self, filename: str):
        if filename in self._loaded_files:
            self.stats['cache_hits']+=1
            return self._loaded_files[filename]
        path=self.root/'builtin'/filename
        raw=json.loads(path.read_text(encoding='utf-8-sig'))
        data=raw.get('presets',raw)
        if not isinstance(data,dict): raise ValueError(f'Niepoprawny plik presetów: {path.name}')
        self._loaded_files[filename]=data
        self.stats['file_loads']+=1
        return data
    def __getitem__(self,key):
        if key in self._deleted: raise KeyError(key)
        if key in self._overrides: return self._overrides[key]
        meta=self._ensure_index()['presets'].get(key)
        if meta is None: raise KeyError(key)
        return self._load_file(meta['file'])[key]
    def __setitem__(self,key,value):
        self._deleted.discard(key); self._overrides[key]=value
    def __delitem__(self,key):
        if key not in self: raise KeyError(key)
        self._overrides.pop(key,None); self._deleted.add(key)
    def __iter__(self)->Iterator:
        names=list(self._ensure_index()['presets'])
        for name in names:
            if name not in self._deleted: yield name
        for name in self._overrides:
            if name not in self._deleted and name not in self._ensure_index()['presets']: yield name
    def __len__(self): return sum(1 for _ in self)
    def __contains__(self,key):
        return key not in self._deleted and (key in self._overrides or key in self._ensure_index()['presets'])
    def get_metadata(self,name):
        return dict(self._ensure_index()['presets'].get(name,{}) or {})
    def iter_metadata_items(self):
        for name, meta in self._ensure_index()['presets'].items():
            if name not in self._deleted:
                yield name, self._overrides.get(name, dict(meta))
        for name, value in self._overrides.items():
            if name not in self._deleted and name not in self._ensure_index()['presets']:
                yield name, value
    def categories(self): return dict(self._ensure_index().get('categories',{}))
    def preload_category(self,category):
        meta=self.categories().get(category)
        return {} if not meta else self._load_file(meta['file'])
    def clear_cache(self): self._loaded_files.clear()
    def diagnostics(self):
        return {**self.stats,'catalog_count':len(self),'loaded_files':len(self._loaded_files),'overrides':len(self._overrides)}


class CombinedPresetView(MutableMapping):
    """Widok fabrycznych presetów lazy + pełnych presetów użytkownika.
    get()/[] ładuje pełną definicję, items() używa lekkich metadanych.
    """
    def __init__(self, builtin: LazyPresetLibrary, custom: dict):
        self.builtin=builtin; self.custom=custom
    def __getitem__(self,key):
        if key in self.custom: return self.custom[key]
        return self.builtin[key]
    def __setitem__(self,key,value): self.custom[key]=value
    def __delitem__(self,key):
        if key in self.custom: del self.custom[key]
        else: del self.builtin[key]
    def __iter__(self):
        seen=set()
        for k in self.builtin:
            seen.add(k); yield k
        for k in self.custom:
            if k not in seen: yield k
    def __len__(self): return len(set(self.builtin) | set(self.custom))
    def items(self):
        yielded=set()
        for name,meta in self.builtin.iter_metadata_items():
            yielded.add(name); yield name, self.custom.get(name,meta)
        for name,preset in self.custom.items():
            if name not in yielded: yield name,preset
