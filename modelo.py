import pandas as pd
import re, unicodedata

def norm(x):
    return ' '.join(''.join(c for c in unicodedata.normalize('NFKD',str(x)) if not unicodedata.combining(c)).upper().split())
def preparar(d):
    d=d.fillna('').copy(); d.columns=d.columns.str.strip().str.upper()
    required=['CEDULA','DOCENTE','VINCULACION','SEDE','FACULTAD','CARRERA','FILIACION','AUTOR_COAUTOR','TIPO','TITULO','BASE_INDEXADA','CUARTIL','DOI','FECHA_PUBLICACION']
    if missing:=set(required)-set(d.columns): raise ValueError('Faltan columnas: '+', '.join(sorted(missing)))
    d['_ORD']=range(len(d)); d['AÑO']=pd.to_datetime(d.FECHA_PUBLICACION,errors='coerce').dt.year.astype('Int64'); d['MES']=pd.to_datetime(d.FECHA_PUBLICACION,errors='coerce').dt.strftime('%Y-%m')
    for c in ['FACULTAD','CARRERA','SEDE','VINCULACION','BASE_INDEXADA','CUARTIL','FILIACION','AUTOR_COAUTOR']:
        d[c]=d[c].map(norm).replace('', 'SIN INFORMACION')
    d['TIPO_N']=d.TIPO.map(norm); d['DOI_VALIDO']=d.DOI.str.lower().str.extract(r'(10\.\d{4,9}/[^\s?#]+)',expand=False).fillna('').str.rstrip('.,;')
    d['_TIT']=d.TITULO.map(norm); d['_GRUPO']=d.TIPO_N+'|'+d['_TIT']; d.loc[d['_TIT'].eq(''),'_GRUPO']='SIN TITULO|'+d['_ORD'].astype(str)
    # Unificar títulos sin DOI únicamente cuando el grupo tiene un DOI inequívoco.
    lookup=d[d.DOI_VALIDO.ne('')].groupby('_GRUPO').DOI_VALIDO.agg(lambda x: x.iloc[0] if x.nunique()==1 else '')
    doi=d.DOI_VALIDO.mask(d.DOI_VALIDO.eq(''),d['_GRUPO'].map(lookup).fillna(''))
    d['CLAVE']=d['_GRUPO'].where(doi.eq(''),d.TIPO_N+'|DOI|'+doi)
    def categoria(r):
        t,b=r.TIPO_N,r.BASE_INDEXADA
        if t=='ARTICULO DE IMPACTO': return 'Artículos en bases de impacto'
        if t=='ARTICULO REGIONAL':
            if 'CATALOGO' in b and 'LATINDEX' in b:return 'Artículos Latindex Catálogo'
            if 'DIRECTORIO' in b:return 'Latindex Directorio (revisión)'
            return 'Artículos Bases Regionales'
        if t=='CAPITULO' and norm(r.get('TIPO_DOCUMENTAL',''))=='CONFERENCE PROCEEDINGS':return 'Conference Proceedings'
        if t=='CAPITULO' and 'SCOPUS' in b:return 'Capítulos Scopus (proceedings por verificar)'
        return {'LIBRO':'Libros','CAPITULO':'Capítulos de libro','PONENCIA':'Ponencias'}.get(t,'Otros')
    d['CATEGORIA']=d.apply(categoria,axis=1)
    return d

def atribuir(d):
    d=d.copy(); d['_prioridad']=d.AUTOR_COAUTOR.ne('AUTOR').astype(int)
    d['_persona']=d.CEDULA.where(d.CEDULA.ne(''),d.DOCENTE.map(norm))
    p=d.sort_values(['_prioridad','_ORD']).drop_duplicates(['CLAVE','_persona'])
    n=p[p.AUTOR_COAUTOR.eq('AUTOR')].groupby('CLAVE').size()
    u=p.drop_duplicates('CLAVE').copy(); u['AUTORES_REGISTRADOS']=u.CLAVE.map(n).fillna(0).astype(int)
    u['ATRIBUCION']=u.AUTORES_REGISTRADOS.map(lambda x:'Autor declarado único' if x==1 else ('Varios autores: primer registro' if x>1 else 'Solo coautor: primer registro'))
    return p,u

def ponderar(d,proc=False,inter=False):
    d=d.copy()
    def peso(r):
        t,b,q=r.TIPO_N,r.BASE_INDEXADA,r.CUARTIL
        if t=='LIBRO':return 1.,'LCL'
        es_acta = t=='CAPITULO' and norm(r.get('TIPO_DOCUMENTAL',''))=='CONFERENCE PROCEEDINGS'
        if es_acta and 'SCOPUS' not in b: return 0.,'Proceedings: indexación pendiente'
        if t=='CAPITULO' and not es_acta:
            n=pd.to_numeric(r.get('TOTAL_CAPITULOS',''),errors='coerce')
            if pd.notna(n) and n>=1 and float(n).is_integer():
                return 1./n,('LCL discrepancia ISBN' if 'DISCREPANTES' in norm(r.get('ESTADO_TOTAL_CAPITULOS','')) else 'LCL')
            return .10,'LCL estimado (0,10)'
        if t.startswith('ARTICULO') or es_acta:
            if q in ['Q1','Q2','Q3','Q4']:return {'Q1':1.,'Q2':.9,'Q3':.8,'Q4':.7}[q],'PPC'
            if b in ['SCOPUS','WEB OF SCIENCE','WOS'] or (es_acta and 'SCOPUS' in b):return .6,'PPC'
            if 'LATINDEX' in b and 'CATALOGO' in b:return .2,'PPC'
            if b in ['ERIHPLUS','DOAJ','SCIELO','REDALYC']:return .5,'PPC'
        return 0.,'No ponderado'
    vals=[peso(r) for _,r in d.iterrows()]; d['PESO_BASE']=[v[0] for v in vals]; d['COMPONENTE']=[v[1] for v in vals]; d['PESO_FINAL']=d.PESO_BASE
    if inter:
        a=d[d.TIPO_N.str.startswith('ARTICULO') & d.COMPONENTE.eq('PPC') & d.PESO_BASE.gt(0)].copy(); a['gain']=(1-a.PESO_BASE).clip(upper=.21); ids=a[a.gain.gt(0)].sort_values('gain',ascending=False).head(int(.21*len(a))).index; d.loc[ids,'PESO_FINAL']=(d.loc[ids,'PESO_BASE']+.21).clip(upper=1)
    return d
