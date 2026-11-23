"""CrossPrice assistant: a small model, trained from scratch, that understands price questions.

text.py   — normalise + tokenise Arabic / English / Franco text
vocab.py  — phones, stores, conditions and how people write them
data.py   — generates labelled training questions from templates
model.py  — the neural networks (NumPy only): intent classifier + slot tagger
train.py  — builds the data, trains, evaluates, saves model.npz
nlu.py    — question → intent + entities (model + normalisers)
answer.py — intent + entities → answer from the Gold serving tables
"""
