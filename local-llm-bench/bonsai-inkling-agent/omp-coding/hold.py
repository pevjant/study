"""run.sh has verified the server. Keep it alive until the local OMP runner finishes this model."""
import sys
print('BENCH_READY '+sys.argv[1], flush=True)
if sys.stdin.readline().strip()!='done': raise SystemExit('client disconnected')
