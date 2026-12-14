"""Point d'entrée gelé de p4i (PyInstaller, DEC-015)."""
from p4i.cli import main

raise SystemExit(main())
