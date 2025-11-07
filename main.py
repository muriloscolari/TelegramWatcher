import os
import re
import asyncio
from telethon import TelegramClient, events
from telethon.tl.types import Channel, Chat
from dotenv import load_dotenv
import requests
from datetime import datetime

# Carrega variáveis do .env
load_dotenv()

# Configurações do Telegram
API_ID = os.getenv('TELEGRAM_API_ID')
API_HASH = os.getenv('TELEGRAM_API_HASH')
PHONE = os.getenv('TELEGRAM_PHONE')
GROUP_ID_STR = os.getenv('TELEGRAM_GROUP_ID', 'None')

# Configurações do ntfy.sh
NTFY_TOPIC = os.getenv('NTFY_TOPIC')
NTFY_SERVER = os.getenv('NTFY_SERVER', 'https://ntfy.sh')

# Keywords para buscar
KEYWORDS_STR = os.getenv('KEYWORDS', 'ssd,nvme,m.2,solid state')
KEYWORDS = [k.strip().lower() for k in KEYWORDS_STR.split(',')]

# Tenta converter GROUP_ID
try:
    GROUP_ID = int(GROUP_ID_STR) if GROUP_ID_STR != 'None' else None
except:
    GROUP_ID = None

print("🚀 Monitor de Ofertas SSD - Iniciando...")
print(f"📱 Telefone: {PHONE}")
print(f"🔔 Tópico ntfy: {NTFY_TOPIC}")
print(f"🔍 Palavras-chave: {', '.join(KEYWORDS)}")

# Cliente do Telegram
client = TelegramClient('session_ofertas', API_ID, API_HASH)

def enviar_notificacao(titulo, mensagem, prioridade='default', link=None):
    """Envia notificação via ntfy.sh"""
    try:
        headers = {
            'Priority': prioridade,
            'Tags': 'shopping,moneybag'
        }
        
        # Adiciona título e link de forma segura
        if titulo:
            headers['Title'] = titulo
        
        if link:
            headers['Click'] = link
            headers['Actions'] = f'view, Ver Oferta, {link}'
        
        response = requests.post(
            f"{NTFY_SERVER}/{NTFY_TOPIC}",
            data=mensagem.encode('utf-8'),
            headers=headers,
            timeout=10
        )
        
        if response.status_code == 200:
            print(f"✅ Notificação enviada: {titulo}")
            return True
        else:
            print(f"❌ Erro ao enviar notificação: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Erro ao enviar notificação: {e}")
        return False

def contem_keyword(texto):
    """Verifica se o texto contém alguma keyword"""
    texto_lower = texto.lower()
    
    # Remove acentos e caracteres especiais para melhor matching
    texto_normalizado = re.sub(r'[^\w\s]', '', texto_lower)
    
    for keyword in KEYWORDS:
        # Busca a keyword como palavra isolada ou parte de palavra
        if keyword in texto_normalizado or keyword in texto_lower:
            return True, keyword
    
    return False, None

async def listar_grupos():
    """Lista todos os grupos/canais disponíveis"""
    print("\n📋 Listando seus grupos e canais...\n")
    
    async for dialog in client.iter_dialogs():
        if isinstance(dialog.entity, (Channel, Chat)):
            print(f"Nome: {dialog.name}")
            print(f"ID: {dialog.id}")
            print(f"Tipo: {'Canal' if isinstance(dialog.entity, Channel) and dialog.entity.broadcast else 'Grupo'}")
            print("-" * 50)
    
    print("\n💡 Copie o ID do grupo desejado e cole no arquivo .env na variável TELEGRAM_GROUP_ID")
    print("Depois reinicie o script!\n")

@client.on(events.NewMessage)
async def handler_mensagem(event):
    """Processa novas mensagens"""
    try:
        # Se não tem GROUP_ID configurado, ignora
        if GROUP_ID is None:
            return
        
        # Verifica se a mensagem é do grupo monitorado
        if event.chat_id != GROUP_ID:
            return
        
        # Pega o texto da mensagem
        texto = event.message.message or ""
        
        # Verifica se contém keyword
        contem, keyword_encontrada = contem_keyword(texto)
        
        if contem:
            # Pega info do chat
            chat = await event.get_chat()
            chat_nome = getattr(chat, 'title', 'Grupo')
            
            # Monta a mensagem da notificação
            preview = texto[:200] + "..." if len(texto) > 200 else texto
            
            # Link da mensagem (se disponível)
            link = None
            if hasattr(chat, 'username') and chat.username:
                link = f"https://t.me/{chat.username}/{event.message.id}"
            
            # Envia notificação
            enviar_notificacao(
                titulo=f"SSD Encontrado! ({keyword_encontrada})",
                mensagem=f"{chat_nome}\n\n{preview}",
                prioridade='high',
                link=link
            )
            
            # Log no console
            print(f"\n{'='*60}")
            print(f"🎯 MATCH ENCONTRADO!")
            print(f"⏰ {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}")
            print(f"🔑 Keyword: {keyword_encontrada}")
            print(f"📝 Preview: {preview}")
            print(f"{'='*60}\n")
    
    except Exception as e:
        print(f"❌ Erro ao processar mensagem: {e}")

async def main():
    """Função principal"""
    try:
        # Conecta ao Telegram
        await client.start(phone=PHONE)
        print("✅ Conectado ao Telegram!")
        
        # Se não tem GROUP_ID, lista os grupos
        if GROUP_ID is None:
            print("\n⚠️  TELEGRAM_GROUP_ID não configurado no .env!")
            await listar_grupos()
            return
        
        # Verifica se o grupo existe
        try:
            grupo = await client.get_entity(GROUP_ID)
            grupo_nome = getattr(grupo, 'title', 'Desconhecido')
            print(f"✅ Monitorando grupo: {grupo_nome} (ID: {GROUP_ID})")
        except Exception as e:
            print(f"❌ Erro ao acessar grupo {GROUP_ID}: {e}")
            print("💡 Execute novamente para listar os grupos disponíveis")
            return
        
        # Envia notificação de teste (sem emojis problemáticos)
        enviar_notificacao(
            titulo="Bot Iniciado",
            mensagem=f"Monitorando: {grupo_nome}\nPalavras-chave: {', '.join(KEYWORDS)}",
            prioridade='low'
        )
        
        print("\n👀 Monitorando mensagens... (Ctrl+C para parar)\n")
        
        # Mantém o bot rodando
        await client.run_until_disconnected()
    
    except KeyboardInterrupt:
        print("\n\n⏹️  Bot interrompido pelo usuário")
    except Exception as e:
        print(f"\n❌ Erro: {e}")
    finally:
        await client.disconnect()

if __name__ == '__main__':
    asyncio.run(main())
