"""Point d'entrée gelé de p4i-service (PyInstaller, DEC-015)."""
from p4i.service import main

raise SystemExit(main())
