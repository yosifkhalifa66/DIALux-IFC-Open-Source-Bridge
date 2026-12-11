import os, shutil

for root, dirs, files in os.walk('.'):
    for f in files:
        if f.endswith('.tsbuildinfo') or f == '.tsbuildinfo':
            try:
                os.remove(os.path.join(root, f))
                print(f'Removed: {os.path.join(root, f)}')
            except:
                pass
    for d in dirs:
        if d == '.cache':
            try:
                shutil.rmtree(os.path.join(root, d))
                print(f'Removed cache: {os.path.join(root, d)}')
            except:
                pass

print('Cleanup done')