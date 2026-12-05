"""Start a private Codespaces workbench on a fixed forwarded port."""
import os, re
from webapp import serve

def main():
    name = os.environ.get('CODESPACE_NAME', '')
    domain = os.environ.get('GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN', '')
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]*', name) or domain != 'app.github.dev':
        raise SystemExit('Run this command inside GitHub Codespaces. For local use: python nexus.py serve')
    origin = f'https://{name}-8765.{domain}'
    os.environ['NEXUS_CODESPACES_ORIGIN'] = origin
    print(f'Keep port 8765 PRIVATE. Open {origin}/studio', flush=True)
    serve(port=8765, db='cloud-test.db')

if __name__ == '__main__':
    main()
