"""Ícones dos aplicativos nas cores originais.

O DashHub pede o ícone ao macOS, que devolve o estilo escolhido em Ajustes (transparente, tingido, escuro): no
transparente, tudo sai cinza. Aqui, só em memória, o ícone vem do arquivo dentro do próprio aplicativo."""
import re
import sys

LADO = 128


def original(caminho):
    """PNG do ícone do .app, ou None se ele não trouxer um arquivo de ícone."""
    import objc
    from AppKit import (NSBitmapImageRep, NSBundle, NSCompositingOperationSourceOver, NSGraphicsContext, NSImage,
                        NSImageInterpolationHigh, NSMakeRect, NSZeroRect)

    achou = re.match(r"(.+?\.app)(/|$)", caminho or "")
    if not achou:
        return None
    with objc.autorelease_pool():
        pacote = NSBundle.bundleWithPath_(achou[1])
        nome = pacote is not None and (pacote.infoDictionary() or {}).get("CFBundleIconFile")
        arquivo = nome and (pacote.pathForImageResource_(nome) or pacote.pathForResource_ofType_(nome, "icns"))
        imagem = arquivo and NSImage.alloc().initWithContentsOfFile_(arquivo)
        if not imagem:
            return None
        tela = NSBitmapImageRep.alloc().initWithBitmapDataPlanes_pixelsWide_pixelsHigh_bitsPerSample_samplesPerPixel_hasAlpha_isPlanar_colorSpaceName_bytesPerRow_bitsPerPixel_(
            None, LADO, LADO, 8, 4, True, False, "NSCalibratedRGBColorSpace", 0, 0)
        NSGraphicsContext.saveGraphicsState()
        try:
            contexto = NSGraphicsContext.graphicsContextWithBitmapImageRep_(tela)
            NSGraphicsContext.setCurrentContext_(contexto)
            contexto.setImageInterpolation_(NSImageInterpolationHigh)
            imagem.drawInRect_fromRect_operation_fraction_(NSMakeRect(0, 0, LADO, LADO), NSZeroRect, NSCompositingOperationSourceOver, 1.0)
        finally:
            NSGraphicsContext.restoreGraphicsState()
        return bytes(tela.representationUsingType_properties_(4, {}))


def instalar():
    """Vale para as janelas abertas e para a escolha de ícones do editor. Pode ser chamada sempre."""
    for nome, modulo in list(sys.modules.items()):
        do_sistema = getattr(modulo, "app_icon", None) if nome.endswith(("platform.apps", "routes.images")) else None
        if do_sistema is None or getattr(do_sistema, "da_alerta", False):
            continue

        def app_icon(path="", process="", _antes=do_sistema):
            try:
                return original(path) or _antes(path, process)
            except Exception as e:
                print(f"alerta: ícone: {e!r}", flush=True)
                return _antes(path, process)

        app_icon.da_alerta = True
        modulo.app_icon = app_icon
