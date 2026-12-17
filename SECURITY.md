# Security policy

Do not open a public issue with details of a security vulnerability or with sensitive inputs. Use GitHub's private vulnerability reporting if the repository offers it, or use the maintainer's listed GitHub contact to request a private channel without disclosing details first.

The CLI runs offline and does not send its inputs anywhere. It still reads paths as the current OS user: only point it at files you intend to process, and do not upload private fixtures as CI artifacts.
