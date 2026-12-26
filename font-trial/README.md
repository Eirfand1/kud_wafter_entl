# Font testing

For the English ISO, follow the [Nunito build instructions](../README.md#nunito).

To compare text encoding, spacing and scale in the opening scene, run these commands from the project root:

```sh
python3 tools/typography_probe.py
python3 tools/typography_probe.py --output "Kud Wafter - Typography Probe.iso"
```

Start a New Game in the probe ISO. The first six messages use the same sample text. Compare the gaps between `iiii` and `WWWW` and the tails of `gjpqy`.

See the [test cases](NOTES.md#run-the-probe) and [renderer notes](NOTES.md#dialogue-spacing-preview) for measurements.
