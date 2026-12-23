"""Genera una grabación falsa (video de prueba + "habla" con pausas) para probar `editar`.

Uso: python scripts/generar_muestra.py [salida.mp4]
No necesita cámara ni archivos tuyos: sirve para verificar la instalación.
"""
import subprocess
import sys

salida = sys.argv[1] if len(sys.argv) > 1 else "entrada/muestra.mp4"
if "/" in salida:
    import os
    os.makedirs(os.path.dirname(salida), exist_ok=True)
# 2 s de "voz" (tono) y 1.2 s de silencio, repetido, durante 20 s. Horizontal 1280x720.
audio = "aevalsrc='0.4*sin(2*PI*(180+40*sin(2*PI*3*t))*t)*lt(mod(t,3.2),2.0)':s=48000:d=20"
subprocess.run(
    ["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30:d=20",
     "-f", "lavfi", "-i", audio, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", salida],
    check=True,
)
print(f"Muestra creada: {salida}")
