"""Five-locale, accessible contact form. No recipient, secret or user data in the build."""
from html import escape

ENDPOINT = "https://www.cagdasinal.com.tr/wp-json/portfolio-contact/v1/message"
PRIVACY = "https://www.cagdasinal.com.tr/iletisim/#kvkk"
FALLBACK = "https://www.cagdasinal.com.tr/iletisim/"
COPY = {
    "en": {
        "title": "You are welcome to contact me", "intro": "For research, writing or project enquiries.",
        "name": "Your name", "email": "Email", "subject": "Subject", "message": "Message",
        "privacy": "Only information needed for a reply is required; sensitive records are not needed.", "privacy_label": "Privacy notice",
        "send": "Send message", "pending": "Submitting…", "accepted": "Accepted by the site's mail system. Thank you.",
        "invalid": "Some details appear to be missing or invalid. You can review the form and try again.", "limited": "The service is receiving too many requests. You can try again shortly.",
        "failed": "Submission has not been confirmed. Your message is still here, and the alternative contact channel is available.",
        "disabled": "The form requires JavaScript. Alternative contact channel",
        "fallback": "Alternative contact channel",
    },
    "tr": {
        "title": "Benimle iletişime geçebilirsiniz", "intro": "Araştırma, yayın veya proje görüşmeleri için.",
        "name": "Adınız", "email": "E-posta", "subject": "Konu", "message": "Mesajınız",
        "privacy": "Yanıt verebilmem için gerekli bilgiler yeterlidir; hassas kişisel bilgilere ihtiyaç yoktur.", "privacy_label": "KVKK bilgilendirmesi",
        "send": "Mesaj gönder", "pending": "Gönderiliyor…", "accepted": "Mesaj, sitenin e-posta sistemi tarafından kabul edildi. Teşekkürler.",
        "invalid": "Bazı bilgiler eksik veya geçersiz görünüyor. Alanları yeniden kontrol edebilirsiniz.", "limited": "Şu anda çok fazla istek alınıyor. Bir süre sonra tekrar deneyebilirsiniz.",
        "failed": "Gönderim henüz doğrulanamadı. Mesajınız korunuyor; dilerseniz diğer iletişim kanalını kullanabilirsiniz.",
        "disabled": "Form JavaScript gerektirir. Diğer iletişim kanalı",
        "fallback": "Alternatif iletişim kanalı",
    },
    "es": {
        "title": "Puede ponerse en contacto conmigo", "intro": "Consultas sobre investigación, publicaciones o proyectos.",
        "name": "Nombre", "email": "Correo electrónico", "subject": "Asunto", "message": "Mensaje",
        "privacy": "Solo se necesita la información necesaria para responder; no hacen falta datos sensibles.", "privacy_label": "Aviso de privacidad",
        "send": "Enviar mensaje", "pending": "Enviando…", "accepted": "El sistema de correo del sitio ha aceptado el mensaje. Gracias.",
        "invalid": "Parece que faltan algunos datos o no son válidos. Puede revisar el formulario e intentarlo de nuevo.", "limited": "El servicio está recibiendo demasiadas solicitudes. Puede intentarlo más tarde.",
        "failed": "No se ha confirmado el envío. Su mensaje sigue aquí y dispone de un canal de contacto alternativo.",
        "disabled": "El formulario requiere JavaScript. Canal de contacto alternativo",
        "fallback": "Canal de contacto alternativo",
    },
    "ko": {
        "title": "저에게 연락하실 수 있습니다", "intro": "연구, 출판 및 프로젝트 관련 문의.",
        "name": "이름", "email": "이메일", "subject": "제목", "message": "메시지",
        "privacy": "답변에 필요한 정보만 있으면 충분하며 민감한 정보는 필요하지 않습니다.", "privacy_label": "개인정보 안내",
        "send": "메시지 보내기", "pending": "전송 중…", "accepted": "사이트의 메일 시스템에서 메시지를 접수했습니다. 감사합니다.",
        "invalid": "일부 정보가 누락되었거나 올바르지 않은 것 같습니다. 입력 내용을 확인한 후 다시 시도하실 수 있습니다.", "limited": "현재 요청이 많습니다. 잠시 후 다시 시도하실 수 있습니다.",
        "failed": "접수가 아직 확인되지 않았습니다. 입력 내용은 유지되며 다른 문의 채널을 이용하실 수 있습니다.",
        "disabled": "이 양식에는 JavaScript가 필요합니다. 대체 문의 채널",
        "fallback": "대체 문의 채널",
    },
    "zh-hans": {
        "title": "欢迎与我联系", "intro": "研究、出版或项目相关咨询。",
        "name": "姓名", "email": "电子邮箱", "subject": "主题", "message": "留言",
        "privacy": "只需提供回复所需的信息，无需提交敏感资料。", "privacy_label": "隐私说明",
        "send": "发送留言", "pending": "正在提交…", "accepted": "网站邮件系统已接收留言。谢谢。",
        "invalid": "部分信息可能缺失或无效。您可以检查后再次提交。", "limited": "当前请求较多，您可以稍后再次尝试。",
        "failed": "尚未确认提交成功。您的留言仍保留在此处，也可以通过其他渠道联系。",
        "disabled": "此表单需要 JavaScript。备用联系渠道",
        "fallback": "备用联系渠道",
    },
}


def render(locale: str) -> str:
    t = COPY[locale]
    h = lambda key: escape(t[key], quote=True)
    attrs = " ".join(f'data-{s}="{h(s)}"' for s in ("pending", "accepted", "invalid", "limited", "failed"))
    return f"""<aside class="portfolio-contact" aria-labelledby="h-portfolio-contact">
<h3 id="h-portfolio-contact">{h('title')}</h3><p class="contact-intro">{h('intro')}</p>
<form id="portfolio-contact-form" method="post" data-endpoint="{ENDPOINT}" {attrs} aria-describedby="contact-privacy">
<fieldset id="contact-fields">
<div class="contact-row">
<div class="contact-field"><label for="contact-name">{h('name')}</label><input id="contact-name" name="name" type="text" autocomplete="name" maxlength="80" required></div>
<div class="contact-field"><label for="contact-email">{h('email')}</label><input id="contact-email" name="email" type="email" autocomplete="email" maxlength="254" required></div>
</div>
<div class="contact-field"><label for="contact-subject">{h('subject')}</label><input id="contact-subject" name="subject" type="text" maxlength="120" required></div>
<div class="contact-field"><label for="contact-message">{h('message')}</label><textarea id="contact-message" name="message" rows="3" maxlength="1200" required></textarea></div>
<div class="contact-trap" aria-hidden="true"><label for="contact-website">Website</label><input id="contact-website" name="website" type="text" tabindex="-1" autocomplete="off"></div>
<div class="contact-actions"><button type="submit" id="contact-submit" disabled>{h('send')}</button><a href="{FALLBACK}">{h('fallback')}</a></div>
</fieldset>
<p id="contact-privacy" class="contact-privacy">{h('privacy')} <a href="{PRIVACY}">{h('privacy_label')}</a></p>
<p id="contact-status" role="status" aria-live="polite" aria-atomic="true"></p>
<noscript><p>{h('disabled')}: <a href="{FALLBACK}">{h('fallback')}</a></p></noscript>
</form>
</aside>"""
