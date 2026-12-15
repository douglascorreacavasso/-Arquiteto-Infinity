"""Conservative classification for text-producing conversational models."""
import re

def capability(name, metadata=None):
    data=metadata if isinstance(metadata,dict) else {}
    arch=data.get('architecture') if isinstance(data.get('architecture'),dict) else {}
    details=data.get('details') if isinstance(data.get('details'),dict) else {}
    low=name.casefold()
    family=str(details.get('family','')).casefold()
    # Negative ID signals take precedence over generic family names (Gemini, GPT, Qwen).
    groups=[
        ('Imagem / geração',r'(?:^|[/_.:-])(?:dall[.-]?e|gpt-image|imagen|imagegen|image-generation|text-to-image|stable[-_.]?diffusion|sdxl|sd3|flux|z-image|hidream|recraft|ideogram|kandinsky|qwen[-_.]?image|nano[-_.]?banana|seedream|cogview|playground-v2|pixart|sana)(?:$|[/_.:\d-])|(?:^|[-_/])image(?:[-_:./]|$)|(?:^|[-_/])diffusion(?:[-_:./]|$)'),
        ('Embeddings / ranking',r'embed|(?:^|[/_.:-])(?:bge|e5|rerank|reranker|bert|clip|siglip)(?:$|[/_.:\d-])'),
        ('Áudio / vídeo',r'(?:^|[/_.:-])(?:whisper|tts|stt|asr|audio|speech|transcribe|transcription|musicgen|stable-audio|suno|veo|sora|wan|hunyuanvideo|ltx-video|video|realtime)(?:$|[/_.:\d-])'),
        ('Ferramenta especializada',r'(?:^|[/_.:-])(?:moderation|guard|safeguard|classifier|reward|ocr)(?:$|[/_.:\d-])')
    ]
    for label,pattern in groups:
        if re.search(pattern,low) or (label.startswith('Embeddings') and re.search(pattern,family)):
            return {'text_eligible':False,'category':label,'reason':'Identificador de modelo especializado, fora da conversa textual'}
    def strings(v): return {x.casefold() for x in v if isinstance(x,str)} if isinstance(v,list) else set()
    outputs=strings(arch.get('output_modalities') or data.get('output_modalities'))
    inputs=strings(arch.get('input_modalities') or data.get('input_modalities'))
    caps=strings(data.get('capabilities'))
    vision='image' in inputs or 'vision' in caps or bool(re.search(r'vision|llava|minicpm-v|qwen[^:]*vl|(?:^|[/_-])gemma[34](?:[:._-]|$)',low))
    if outputs and 'text' not in outputs:
        return {'text_eligible':False,'category':'Saída não textual','reason':'Catálogo declara saída: '+', '.join(sorted(outputs))}
    if inputs and 'text' not in inputs:
        return {'text_eligible':False,'category':'Entrada não textual','reason':'Catálogo não declara entrada de texto'}
    if caps and 'completion' not in caps:
        return {'text_eligible':False,'category':'Sem completion','reason':'Capacidades Ollama não incluem completion'}
    methods=strings(data.get('supportedGenerationMethods'))
    if methods and 'generatecontent' not in methods:
        return {'text_eligible':False,'category':'Sem geração de conversa','reason':'Catálogo não oferece generateContent'}
    if 'text' in outputs or 'completion' in caps:
        return {'text_eligible':True,'category':'Visão + texto' if vision else 'Texto','reason':'Capacidade declarada pelo catálogo'}
    # Recognized conversational families; unknown aliases need explicit verification.
    known=bool(re.search(r'(?:^|[/_.:-])(?:gpt|chatgpt|claude|gemini|gemma|codegemma|llama|codellama|qwen|deepseek|mistral|mixtral|codestral|ministral|phi|glm|nemotron|command|granite|grok|kimi|yi|starcoder|dolphin|hermes|llava|minicpm|vicuna|solar|olmo|magistral|smollm|falcon|mamba|o[134])(?:$|[/_.:\d-])',low))
    if known or low=='openrouter/free':
        return {'text_eligible':True,'category':'Visão + texto' if vision else 'Texto','reason':'Família conversacional reconhecida; teste recomendado'}
    return {'text_eligible':None,'category':'Não confirmado','reason':'Capacidade textual desconhecida; confirme com teste individual'}
