---
name: name-client-symbol
description: Find a class, field or method of the revision 149 client by its real or obfuscated name, and record a new name with its evidence in client-names.tsv.
---

# Name a client symbol

Do this before you read `gamepack-149.jar` with `javap`.

## Look a name up

```bash
uv run scripts/lookup-client.py <name>
```

`<name>` is a real name (`vertexSkins`), an obfuscated pair (`dv.ae`) or a class and member (`ModelData.light`). For each match, [lookup-client.py](../../../scripts/lookup-client.py) prints the kind, the real name, the obfuscated name, the descriptor, the file and line range in the named source, its callers and callees, and the notes in `docs/` and `spec/` that cite it.

The names come from [client-names.tsv](../../../docs/research/client-names.tsv). The source folder is `$NAMED_CLIENT_DIR/src`. When it is missing, build it once as [the named client README](../../../scripts/named-client/README.md) says:

```bash
scripts/named-client/build.sh --gamepack <path to gamepack-149.jar>
```

## Record a name

When a session gives a name to a placeholder (a mapper name of the form `class`, `field`, `method` or `vmethod` plus digits), add one row to `docs/research/client-names.tsv`. The columns are `kind`, `obf_class`, `obf_member`, `descriptor`, `name` and `evidence`. The evidence is a link to what shows that the name fits, such as the path of a research file. Rows from the mapper carry `runelite-mapper`.

## Limits

- The checker of the mapper reported 48 errors from revision 170 to 149. A name that it flagged can be absent, or sit on another class.
- Two builds on different JDK patch versions differed in two rows.

Check a name that a decoder or a test depends on against `javap` before you use it.
