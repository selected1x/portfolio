# LiteratureLab

Turkish-language Streamlit workspace to screen publication records, tag evidence, keep review notes and export a matrix. The review store checks a revision counter to avoid overwriting newer edits. Suggested tags require human review.

## Local demo

Run from this folder in a fresh Python environment.

```sh
python -m pip install -r requirements.txt
python demo.py
```

Set the LITERATURELAB_PASSWORD environment variable locally. On Windows with PowerShell 7, use the following commands.

```powershell
$env:LITERATURELAB_PASSWORD = Read-Host -MaskInput
python -m streamlit run app.py --server.address 127.0.0.1
```

Run demo.py once. It refuses to replace an existing arsiv.db. The demo does not include the original papers or user notes. Keep the review workspace local.
