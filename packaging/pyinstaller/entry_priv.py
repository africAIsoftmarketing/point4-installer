"""Point d'entrée gelé de p4i-priv (PyInstaller, DEC-015)."""
from p4i.priv import main

raise SystemExit(main())
