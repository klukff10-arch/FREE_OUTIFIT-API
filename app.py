from flask import Flask, request, jsonify, send_file
import requests
from PIL import Image
from io import BytesIO
from concurrent.futures import ThreadPoolExecutor
import os
import logging

app = Flask(__name__)
executor = ThreadPoolExecutor(max_workers=10)
session = requests.Session()

# --- CONFIGURAÇÕES ---
API_KEY = "Alone"
BACKGROUND_FILENAME = "outfit.png"
IMAGE_TIMEOUT = 10
CANVAS_SIZE = (800, 800)

# Configurar logs para debug
logging.basicConfig(level=logging.DEBUG)

def fetch_player_info(uid: str, region: str = 'br'):
    """
    Busca informações do jogador usando a API do Alone
    """
    try:
        # Usando a API que funciona (do Alone)
        url = f"https://outfitapibyalonev1.vercel.app/outfit-image?uid={uid}&key=Alone&region={region}"
        print(f"🔍 Buscando: {url}")
        
        resp = session.get(url, timeout=IMAGE_TIMEOUT)
        resp.raise_for_status()
        
        dados = resp.json()
        print(f"✅ Dados recebidos! Chaves: {list(dados.keys()) if isinstance(dados, dict) else 'Não é dict'}")
        return dados
    except Exception as e:
        print(f"❌ Erro ao buscar jogador: {e}")
        return None

def fetch_image(url):
    """
    Baixa uma imagem de uma URL
    """
    try:
        print(f"🖼️ Baixando: {url}")
        r = session.get(url, timeout=IMAGE_TIMEOUT)
        r.raise_for_status()
        img = Image.open(BytesIO(r.content)).convert("RGBA")
        return img
    except Exception as e:
        print(f"❌ Erro ao baixar imagem: {e}")
        return None

@app.route('/outfit-image', methods=['GET'])
def outfit_image():
    """
    Rota principal que gera a imagem com outfits
    """
    # Pega parâmetros da URL
    uid = request.args.get('uid')
    key = request.args.get('key')
    region = request.args.get('region', 'br')  # Padrão: Brasil
    
    # Validações
    if key != API_KEY:
        return jsonify({'error': 'Invalid API key'}), 401
    if not uid:
        return jsonify({'error': 'Missing uid parameter'}), 400
    
    print(f"🎯 Processando UID: {uid}, Região: {region}")
    
    # Busca dados do jogador
    data = fetch_player_info(uid, region)
    if not data:
        return jsonify({'error': 'Player not found or API error'}), 500
    
    # --- EXTRAI OS IDs ---
    # Tenta diferentes formatos de resposta
    outfit_ids = []
    weapon_ids = []
    
    # Formato 1: Resposta direta do Alone
    if isinstance(data, dict):
        # Pega outfits
        outfit_ids = data.get("equippedItems", []) or data.get("outfits", []) or data.get("items", [])
        
        # Pega armas
        weapon_ids = data.get("weaponSkinShows", []) or data.get("weapons", [])
        
        # Se não achou, tenta dentro de profileInfo
        if not outfit_ids and "profileInfo" in data:
            outfit_ids = data["profileInfo"].get("equippedItems", [])
        
        if not weapon_ids and "playerData" in data:
            weapon_ids = data["playerData"].get("weaponSkinShows", [])
    
    print(f"🎨 Outfits encontrados: {len(outfit_ids)} - {outfit_ids[:3] if outfit_ids else 'Nenhum'}")
    print(f"🔫 Armas encontradas: {len(weapon_ids)} - {weapon_ids[:3] if weapon_ids else 'Nenhuma'}")
    
    # Se não tiver outfits, usa fallback (IDs de exemplo)
    if not outfit_ids:
        print("⚠️ Nenhum outfit encontrado, usando fallback")
        outfit_ids = [
            "211000000",  # Camisa
            "214000000",  # Calça
            "208000000",  # Sapato
            "203000000",  # Acessório
            "204000000",  # Mochila
            "205000000",  # Capa
            "212000000"   # Outro
        ]
    
    # --- CARREGA O BACKGROUND ---
    bg_path = os.path.join(os.path.dirname(__file__), BACKGROUND_FILENAME)
    
    if not os.path.exists(bg_path):
        print(f"❌ Background não encontrado: {bg_path}")
        # Cria um background simples se não existir
        bg = Image.new("RGBA", CANVAS_SIZE, (30, 30, 30, 255))
    else:
        bg = Image.open(bg_path).convert("RGBA")
    
    # Redimensiona background
    bg_w, bg_h = bg.size
    canvas_w, canvas_h = CANVAS_SIZE
    scale = max(canvas_w / bg_w, canvas_h / bg_h)
    new_w = int(bg_w * scale)
    new_h = int(bg_h * scale)
    bg = bg.resize((new_w, new_h), Image.LANCZOS)
    
    offset_x = (canvas_w - new_w) // 2
    offset_y = (canvas_h - new_h) // 2
    
    # Cria o canvas
    canvas = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 255))
    canvas.paste(bg, (offset_x, offset_y), bg)
    
    # --- POSIÇÕES DOS OUTFITS (EM CÍRCULO) ---
    positions = [
        {'x': 350, 'y': 30},    # Topo
        {'x': 575, 'y': 130},   # Direita superior
        {'x': 665, 'y': 350},   # Direita
        {'x': 575, 'y': 550},   # Direita inferior
        {'x': 350, 'y': 654},   # Baixo
        {'x': 135, 'y': 550},   # Esquerda inferior
        {'x': 135, 'y': 130},   # Esquerda superior
    ]
    
    # --- COLOCA CADA OUTFIT ---
    outfits_colados = 0
    for idx, outfit_id in enumerate(outfit_ids[:7]):  # Máx 7 outfits
        print(f"🎯 Processando outfit {idx+1}: {outfit_id}")
        
        # Monta URL da imagem
        img_url = f"https://iconapi.wasmer.app/{outfit_id}"
        img = fetch_image(img_url)
        
        if img:
            # Calcula posição
            pos = positions[idx] if idx < len(positions) else {'x': 350, 'y': 350}
            paste_x = offset_x + int(pos['x'] * scale)
            paste_y = offset_y + int(pos['y'] * scale)
            
            # Redimensiona
            size = int(150 * scale)
            img = img.resize((size, size), Image.LANCZOS)
            
            # Cola na imagem
            canvas.paste(img, (paste_x, paste_y), img)
            outfits_colados += 1
            print(f"✅ Outfit {idx+1} colado em ({paste_x}, {paste_y})")
    
    print(f"📊 Total de outfits colados: {outfits_colados}")
    
    # --- COLOCA ARMA (OPCIONAL) ---
    if weapon_ids and len(weapon_ids) > 0:
        weapon_img = fetch_image(f"https://iconapi.wasmer.app/{weapon_ids[0]}")
        if weapon_img:
            size = int(130 * scale)
            weapon_x = offset_x + int(60 * scale)
            weapon_y = offset_y + int(350 * scale)
            weapon_img = weapon_img.resize((size, size), Image.LANCZOS)
            canvas.paste(weapon_img, (weapon_x, weapon_y), weapon_img)
            print("✅ Arma colada na imagem")
    
    # --- SALVA E RETORNA A IMAGEM ---
    output = BytesIO()
    canvas.save(output, format='PNG')
    output.seek(0)
    
    print("✅ Imagem final gerada com sucesso!")
    return send_file(output, mimetype='image/png')

@app.route('/', methods=['GET'])
def home():
    """
    Rota raiz para testar se a API está no ar
    """
    return jsonify({
        'status': 'online',
        'mensagem': 'API de Outfits Free Fire',
        'uso': '/outfit-image?uid=SEU_UID&key=Alone&region=br',
        'exemplo': '/outfit-image?uid=345523455&key=Alone&region=br'
    })

# --- NÃO EXECUTA O SERVIDOR (Vercel cuida disso) ---
# if __name__ == '__main__':
#     app.run(host='0.0.0.0', port=5000, debug=True)
