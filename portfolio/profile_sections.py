"""Compact profile and public resource cards, without unsupported course or API claims."""
from html import escape

PROFILE = 'https://github.com/cagdasinalaof'
# Reviewed public README section hash, not an externally verified career record.
PRACTICE_HASH = 'f6742275c8ee6200'
COPY = {
 'en': ('About', 'EDU', 'API', 'Public GitHub profile', 'Self-described profile', 'Professional background and academic interests', 'Approximately 27 years of software development, from Pascal, Visual Basic and Delphi to full-stack, embedded, Python and AI-enabled systems.', 'Free learning resources', 'Explore existing public project documentation and interactive examples. These are learning references, not formal courses.', 'Depth of Field: interactive visualiser', 'BVL: research documentation', 'Defensive Source Audit: documentation', 'Free API resources', 'Public free API services are planned. The discovery documents below describe resources; they are not callable API services.', 'Discovery metadata (ARD)', 'LLM-readable resource index'),
 'tr': ('Hakkımda', 'EDU', 'API', 'Herkese açık GitHub profili', 'Kendi beyanına dayalı profil', 'Mesleki geçmiş ve akademik ilgi alanları', 'Pascal, Visual Basic ve Delphi’den full-stack, gömülü sistemler, Python ve yapay zekâ destekli sistemlere uzanan yaklaşık 27 yıllık yazılım geliştirme deneyimi.', 'Ücretsiz eğitim kaynakları', 'Herkese açık proje belgelerini ve etkileşimli örnekleri inceleyin. Bunlar öğrenme kaynaklarıdır, resmî kurs değildir.', 'Alan Derinliği: etkileşimli görselleştirme', 'BVL: araştırma dokümantasyonu', 'Defensive Source Audit: dokümantasyon', 'Ücretsiz API kaynakları', 'Herkese açık ücretsiz API hizmetleri planlanıyor. Aşağıdaki keşif belgeleri kaynakları tanımlar; çağrılabilir API hizmetleri değildir.', 'Keşif üst verisi (ARD)', 'LLM tarafından okunabilir kaynak dizini'),
 'es': ('Sobre mí', 'EDU', 'API', 'Perfil público de GitHub', 'Perfil autodeclarado', 'Trayectoria profesional e intereses académicos', 'Aproximadamente 27 años de desarrollo de software, desde Pascal, Visual Basic y Delphi hasta sistemas full-stack, embebidos, Python e inteligencia artificial.', 'Recursos educativos gratuitos', 'Explore documentación pública de proyectos y ejemplos interactivos. Son materiales de aprendizaje, no cursos formales.', 'Profundidad de campo: visualizador interactivo', 'BVL: documentación de investigación', 'Defensive Source Audit: documentación', 'Recursos API gratuitos', 'Se prevén servicios API públicos gratuitos. Los documentos de descubrimiento describen recursos; no son servicios API invocables.', 'Metadatos de descubrimiento (ARD)', 'Índice de recursos legible por LLM'),
 'zh-hans': ('关于我', 'EDU', 'API', 'GitHub 公开个人主页', '本人自述资料', '职业背景与学术兴趣', '约 27 年的软件开发经验，从 Pascal、Visual Basic 和 Delphi 到全栈、嵌入式、Python 和人工智能系统。', '免费学习资源', '浏览公开的项目文档与交互示例。这些是学习参考资料，并非正式课程。', '景深：交互式可视化工具', 'BVL：研究文档', 'Defensive Source Audit：文档', '免费 API 资源', '计划提供公开免费 API 服务。以下发现文档用于描述资源，并非可调用的 API 服务。', '发现元数据（ARD）', '大语言模型可读资源索引'),
 'ko': ('소개', 'EDU', 'API', '공개 GitHub 프로필', '본인이 작성한 프로필', '경력 및 학술 관심 분야', 'Pascal, Visual Basic, Delphi에서 풀스택, 임베디드, Python 및 인공지능 기반 시스템까지 약 27년의 소프트웨어 개발 경력.', '무료 교육 자료', '공개 프로젝트 문서와 대화형 예제를 살펴보세요. 정규 강좌가 아닌 학습 참고 자료입니다.', '피사계 심도: 대화형 시각화', 'BVL: 연구 문서', 'Defensive Source Audit: 문서', '무료 API 자료', '공개 무료 API 서비스는 계획 중입니다. 아래 검색 문서는 리소스를 설명하며 호출 가능한 API 서비스는 아닙니다.', '리소스 검색 메타데이터 (ARD)', '대규모 언어 모델용 리소스 색인'),
}


def navigation(page):
    c = COPY[page['key']]
    return [('about', c[0]), ('edu', c[1]), ('api', c[2])]


def about(page, snap):
    c = COPY[page['key']]
    h = escape
    bio = snap['profile'].get('bio')
    original = f'<p lang="en">{h(bio)}</p>' if bio else ''
    reviewed = (snap.get('readme', {}).get('sections', {}).get('Experience & technical practice') == PRACTICE_HASH
                and not snap.get('readme', {}).get('uncertain'))
    career = f'<p>{h(c[6])}</p>' if reviewed else ''
    return (f'<section id="about" class="section wrap split" aria-labelledby="h-about">'
            f'<div><h2 id="h-about">{h(c[0])}</h2><p>{h(c[5])}</p></div>'
            f'<article class="card profile-summary"><p class="mono">{h(c[4])}</p>{original}{career}'
            f'<ul class="links"><li><a href="{PROFILE}">{h(c[3])}</a></li></ul></article></section>')


def resources(page, facts, snap):
    c = COPY[page['key']]
    h = escape
    # Only list resources which exist in the authoritative repository snapshot.
    names = {repo['name'] for repo in snap['repos']}
    edu = []
    for name, path, label in [('depth-of-field','/depth-of-field/',c[9]), ('bibliographic-verification-lab',PROFILE+'/bibliographic-verification-lab',c[10]), ('defensive-source-audit',PROFILE+'/defensive-source-audit',c[11])]:
        if name in names:
            edu.append(f'<li><a href="{h(path)}">{h(label)}</a></li>')
    # These are static, existing site discovery files, not APIs.
    api = []
    paths = {path for _, path in facts['discovery']}
    for path,label in [('/.well-known/ard.json',c[14]), ('/llms.txt',c[15])]:
        if path in paths:
            api.append(f'<li><a href="{h(path)}">{h(label)}</a></li>')
    return (f'<div class="section wrap resource-pair">'
            f'<section id="edu" class="card" aria-labelledby="h-edu"><p class="eyebrow">EDU</p><h2 id="h-edu">{h(c[7])}</h2><p>{h(c[8])}</p><ul class="resource-links">{"".join(edu)}</ul></section>'
            f'<section id="api" class="card" aria-labelledby="h-api"><p class="eyebrow">API</p><h2 id="h-api">{h(c[12])}</h2><p>{h(c[13])}</p><ul class="resource-links">{"".join(api)}</ul></section></div>')
