# How the evaluation files are labelled

Each set is a plain-text RFP (`NAME.txt`) and its answers (`NAME.json`):

```json
[{"text": "The supplier must ...", "kind": "must", "entry": "backup-recovery"}]
```

- `text`: one complete requirement sentence, bullet or question, copied exactly
  from the RFP (without its number or bullet mark). One sentence is one item.
- Count a sentence only if the bidder has to answer it or commit to it.
  Background, definitions, and instructions about sending the bid (deadline,
  file format, contact address, scoring) are not requirements.
- `kind`: `must` (mandatory), `should` (wanted or optional) or `question`
  (asks the bidder to describe, explain or provide something).
- `entry`: the `id` of the one library entry in `data/sample_library.json`
  that best addresses the topic, or `null` if no entry addresses it.
  An entry on the same topic counts even if it does not meet the requirement
  in full (for example a different number of hours). A person decides that.
