import os
import re
import json
import shutil
import urllib.request
import subprocess
import time
from datetime import datetime, timedelta

# ==========================================
# CONFIGURACIÓN
# ==========================================
# 1. Directorio Base (Donde está el script) para evitar problemas de permisos
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TEMP_DIR = os.path.join(BASE_DIR, "temp_videos")
LOCAL_FONT = os.path.join(TEMP_DIR, "ff_font.ttf") 
OUTPUT_FILE = os.path.join(BASE_DIR, "resumen_semanal_{}.mp4".format(datetime.now().strftime('%Y%m%d')))

# 2. Tu Web App de Google Apps Script
WEB_APP_URL = "https://script.google.com/macros/s/AKfycbz1rlzi-xo6V9qS46nhA7JfL3JBTROFjIchVHKFNLdcipqzBD7wzO9tBYTQcSSLVtnmdA/exec"

# ==========================================
# CÓDIGO PRINCIPAL
# ==========================================
def extract_file_id(url):
    """Extrae el ID de un archivo de los enlaces típicos de Google Drive"""
    match = re.search(r'/d/([a-zA-Z0-9_-]+)', url)
    if match: return match.group(1)
    
    match = re.search(r'id=([a-zA-Z0-9_-]+)', url)
    if match: return match.group(1)
    return None

def download_file(url, output_path):
    """Descarga de Google Drive mediante link de exportación directo"""
    file_id = extract_file_id(url)
    if not file_id:
        print("[-] No se pudo extraer ID de: {}".format(url))
        return False
        
    download_url = "https://drive.google.com/uc?export=download&id={}".format(file_id)
    print("[*] Descargando archivo {}...".format(file_id))
    try:
        # Añadimos headers básicos para evitar algunos bloqueos
        req = urllib.request.Request(download_url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req) as response, open(output_path, 'wb') as out_file:
            data = response.read()
            out_file.write(data)
        return True
    except Exception as e:
        print("[-] Error al descargar {}: {}".format(file_id, e))
        return False

def standardize_video(input_path, output_path):
    """
    Convierte el video a una resolución estándar (1920x1080 horizontal)
    Esto evita errores al momento de unir (concatenar) los clips.
    """
    print("[*] Procesando y estandarizando {}...".format(os.path.basename(input_path)))
    # FFmpeg: forzar 1920x1080 (16:9), añadir barras negras si es necesario
    cmd = [
        "ffmpeg", "-y", "-i", input_path,
        "-vf", "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1",
        "-c:v", "libx264", "-preset", "fast", "-crf", "23",
        "-c:a", "aac", "-ar", "44100", "-b:a", "128k", "-r", "30",
        output_path
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def main():
    if WEB_APP_URL == "LA_URL_DE_TU_WEB_APP":
        print("[!] ERROR: Debes editar el archivo y pegar tu URL en WEB_APP_URL")
        return

    # Verificar FFmpeg
    try:
        subprocess.run(["ffmpeg", "-version"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except FileNotFoundError:
        print("[!] ERROR: FFmpeg no está instalado.")
        return

    # Crear carpeta temporal
    if not os.path.exists(TEMP_DIR):
        try:
            os.makedirs(TEMP_DIR)
        except Exception as e:
            print("[!] ERROR: Sin permiso de escritura: {}".format(e))
            return

    # --- Preparación de fuente ---
    has_local_font = False
    try:
        sys_font = "C:/Windows/Fonts/arial.ttf"
        if os.path.exists(sys_font):
            if os.path.exists(LOCAL_FONT): os.remove(LOCAL_FONT)
            shutil.copy(sys_font, LOCAL_FONT)
            has_local_font = True
    except: pass

    # --- Configuración de imagen de fondo (HORIZONTAL 16:9) ---
    BG_IMAGE = r"C:\Users\andre\.gemini\antigravity\brain\21fb48bd-367d-492e-a302-9f10bb99f260\m_and_ms_background_horizontal_png_1772959806001.png"

    def create_title_clip(text, output_path, bg_color="0x2c3e50", duration=4, is_main=False):
        """Crea un clip de video con fondo de M&Ms en 16:9."""
        safe_text = text.replace("'", "").replace(":", "-").replace("/", "-").replace("\r", "")
        print("[*] Generando carátula Horizontal 16:9 para: '{}'".format(safe_text.replace("\n", " ")))
        
        # Wrapping para 16:9 (podemos poner más letras por línea, unos 22 chars)
        words = safe_text.upper().replace("\n", " ").split(" ")
        lines = []
        current_line = []
        char_count = 0
        
        for w in words:
            if char_count + len(w) > 22: 
                lines.append(" ".join(current_line))
                current_line = [w]
                char_count = len(w)
            else:
                current_line.append(w)
                char_count += len(w) + 1
        if current_line:
            lines.append(" ".join(current_line))

        final_wrapped_text = "\n".join(lines)
        if not is_main and not final_wrapped_text.startswith("RETO"):
            final_wrapped_text = "RETO:\n" + final_wrapped_text

        text_file = output_path + ".txt"
        try:
            with open(text_file, "w", encoding="utf-8") as f:
                f.write(final_wrapped_text)
        except:
            return False

        # El tamaño puede ser mayor en horizontal
        f_size = 140 if is_main else 110
        
        font_path_esc = os.path.abspath(LOCAL_FONT).replace("\\", "/").replace(":", "\\:")
        text_file_esc = os.path.abspath(text_file).replace("\\", "/").replace(":", "\\:")
        
        # Filtro escala 1920:1080
        text_filter = (
            "scale=1920:1080,drawbox=y=0:color=black@0.4:width=iw:height=ih:t=fill,"
            "drawtext=fontfile='{}':textfile='{}':fontcolor=white:fontsize={}:"
            "x=(w-text_w)/2:y=(h-text_h)/2:line_spacing=45:borderw=8:bordercolor=black,"
            "format=yuv420p"
        ).format(font_path_esc, text_file_esc, f_size)

        cmd = [
            "ffmpeg", "-y",
            "-loop", "1", "-i", BG_IMAGE,
            "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", 
            "-vf", text_filter,
            "-c:v", "libx264", "-c:a", "aac", "-shortest", "-r", "30", "-pix_fmt", "yuv420p",
            "-t", str(duration),
            output_path
        ]
        
        try:
            res = subprocess.run(cmd, capture_output=True, text=True)
            if os.path.exists(text_file): os.remove(text_file)
            return res.returncode == 0 and os.path.exists(output_path)
        except:
            return False

    # 1. Calcular fechas de la semana (Lunes a Domingo)
    ahora = datetime.now()
    # lunes = hoy - dias transcurridos desde el lunes (donde lunes=0)
    lunes = ahora - timedelta(days=ahora.weekday())
    lunes_inicio = lunes.replace(hour=0, minute=0, second=0, microsecond=0)
    # domingo = lunes + 6 días (23:59:59)
    domingo_fin = lunes_inicio + timedelta(days=6, hours=23, minutes=59, seconds=59)
    
    start_str = lunes_inicio.strftime('%Y-%m-%d')
    end_str = domingo_fin.strftime('%Y-%m-%d')

    api_url = "{}?action=get_approved_evidences&start={}&end={}".format(WEB_APP_URL, start_str, end_str)
    print("\n[*] Filtrando semana: {} al {}".format(start_str, end_str))
    print("[*] Consultando Apps Script...")
    
    try:
        req = urllib.request.Request(api_url)
        with urllib.request.urlopen(req) as response:
            data = json.loads(response.read().decode())
    except Exception as e:
        print("[-] Error de conexión: {}".format(e))
        return

    if not data.get("success"):
        print("[-] No hay datos disponibles.")
        return

    evidencias = data.get("data", [])
    if not evidencias:
        print("[*] No hay evidencias aprobadas. Saliendo...")
        return

    print("[*] Se encontraron {} evidencias.".format(len(evidencias)))

    processed_files = []
    
    # 2. Agrupar por reto
    retos_dict = {}
    for ev in evidencias:
        nombre = ev.get('reto', 'Reto sin nombre')
        if nombre not in retos_dict:
            retos_dict[nombre] = []
        retos_dict[nombre].append(ev)

    # 3. Descargar y generar
    print("\n--- PASO 3: Generando clips con diseño M&M ---")

    # --- INTRO PRINCIPAL ---
    main_intro = os.path.join(TEMP_DIR, "intro_principal.mp4")
    # Chocolate M&M
    if create_title_clip("RESUMEN DE RETOS\nSEMANA M&M", main_intro, bg_color="0x543927", duration=5, is_main=True):
        print("[+] Intro principal añadida.")
        processed_files.append(main_intro)

    clip_count = 0
    # Paleta M&M (Rojo, Naranja, Azul, Verde, Amarillo)
    mm_palette = ["0xE31837", "0xFF6900", "0x00A1E4", "0x00B140", "0xFFD700"]
    
    sorted_retos = sorted(retos_dict.keys())
    
    for r_idx, reto_name in enumerate(sorted_retos):
        clips = retos_dict[reto_name]
        # Generar título por reto
        c_idx = r_idx % len(mm_palette)
        title_path = os.path.join(TEMP_DIR, "title_r{}.mp4".format(r_idx))
        
        display_reto = "RETO:\n{}".format(reto_name.upper())
        if create_title_clip(display_reto, title_path, bg_color=mm_palette[c_idx], duration=4):
            print("[+] Título reto '{}' añadido.".format(reto_name))
            processed_files.append(title_path)
            
        # Descargar los videos de ese reto
        for ev in clips:
            raw_path = os.path.join(TEMP_DIR, "raw_{}.mp4".format(clip_count))
            std_path = os.path.join(TEMP_DIR, "std_{}.mp4".format(clip_count))
            
            print("=== Clip {}/{}: {} por {} ===".format(clip_count+1, len(evidencias), reto_name, ev.get('usuario')))
                
            if download_file(ev["url"], raw_path):
                standardize_video(raw_path, std_path)
                if os.path.exists(std_path):
                    processed_files.append(std_path)
                    
            clip_count += 1

    if not processed_files:
        print("[-] Ningún video procesado.")
        return

    # 4. Crear lista para FFmpeg
    list_file_path = os.path.join(TEMP_DIR, "concat_list.txt")
    with open(list_file_path, "w", encoding="utf-8") as f:
        for p_file in processed_files:
            abs_path = os.path.abspath(p_file).replace("\\", "/")
            f.write("file '{}'\n".format(abs_path))

    # 5. Concatenar y exportar
    print("\n[*] Uniendo todos los clips en el video final...")
    cmd_concat = [
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", list_file_path,
        "-c", "copy", OUTPUT_FILE
    ]
    result = subprocess.run(cmd_concat, capture_output=True, text=True)

    if os.path.exists(OUTPUT_FILE):
        print("\n[+] ¡ÉXITO! Video final guardado en:\n{}".format(os.path.abspath(OUTPUT_FILE)))
    else:
        print("\n[-] Error al generar video final.")
        print(result.stderr[-200:])

    # 6. Enviar a WhatsApp vía Fonnte
    print("\n[*] Enviando resumen semanal a WhatsApp automáticamente...")
    import base64
    try:
        with open(OUTPUT_FILE, "rb") as video_file:
            encoded_string = base64.b64encode(video_file.read()).decode('utf-8')
        
        payload = {
            "action": "upload_and_share_video",
            "base64Data": encoded_string,
            "fileName": os.path.basename(OUTPUT_FILE)
        }
        
        req_post = urllib.request.Request(
            WEB_APP_URL, 
            data=json.dumps(payload).encode('utf-8'),
            headers={'Content-Type': 'application/json'}
        )
        
        with urllib.request.urlopen(req_post) as response:
            raw_res = response.read().decode('utf-8')
            try:
                result = json.loads(raw_res)
                if result.get("success"):
                    print("[+] ¡ÉXITO! Video compartido en el grupo de WhatsApp.")
                else:
                    print("[-] Error Servidor: {}".format(result.get("message") or result.get("error")))
            except json.JSONDecodeError:
                print("[-] Error: El servidor no devolvió una respuesta válida.")
                if "<!DOCTYPE html>" in raw_res:
                    print("    [!] El servidor devolvió una página HTML. Esto sucede si no has actualizado la 'Nueva Versión' en Apps Script.")
                else:
                    print("    Contenido recibido: {}...".format(raw_res[:100]))
    except Exception as e:
        print("[-] Error de red al enviar a WhatsApp: {}".format(e))

    # Limpiar archivos temporales
    try:
        time.sleep(1) 
        shutil.rmtree(TEMP_DIR)
        print("[*] Archivos temporales limpiados.")
    except Exception as e:
        print("[-] No se pudo limpiar la carpeta temporal: {}".format(e))

if __name__ == "__main__":
    main()
