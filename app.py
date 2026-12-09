from pathlib import Path
import os, io
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
from modelo import preparar, atribuir, ponderar
st.set_page_config(page_title='Observatorio científico UAE',layout='wide')
ROOT=Path(__file__).parent
GREEN=['#1B5E20','#388E3C','#66BB6A','#A5D6A7','#1565C0','#80CBC4','#B0BEC5','#DCE775']
a,b=st.columns([1,8]); a.image(str(ROOT/'logo_uagraria.png'),width=90); b.title('Observatorio de Producción Científica UAE')
b.caption('Dirección de Investigación | Análisis institucional e IP preliminar')
up=st.sidebar.file_uploader('Cargar CSV actualizado',type='csv'); path=Path(os.getenv('IIPA_CSV_PATH',str(ROOT/'reporte_produccion_final.csv')))
@st.cache_data
def load(data):
    for enc in ['utf-8-sig','latin-1']:
        try:return preparar(pd.read_csv(io.BytesIO(data),sep=';',encoding=enc,dtype=str,keep_default_na=False))
        except UnicodeDecodeError:continue
    raise ValueError('Codificación no reconocida')
try:
    if up is None and not path.exists():st.info('Cargue el CSV en el menú lateral.');st.stop()
    d=load(up.getvalue() if up else path.read_bytes())
except Exception as e:st.error(str(e));st.stop()
with st.sidebar:
    only=st.checkbox('Solo afiliación UAE',True); base=d[d.FILIACION.eq('SI')] if only else d
    p,u=atribuir(base)
    years=sorted(d['AÑO'].dropna().unique().tolist()); ys=st.multiselect('Años de visualización',years,default=years[-1:]); filters={}
    for c in ['SEDE','FACULTAD','CARRERA','VINCULACION','CATEGORIA','BASE_INDEXADA','CUARTIL']:
        filters[c]=st.multiselect(c,sorted(base[c].unique()),placeholder='Todas')
    mode=st.radio('Unidad de análisis',['Publicaciones únicas atribuidas','Participaciones docentes'])
    page=st.radio('Sección',['Resumen','Facultades y carreras','Docentes','Calidad científica','Líneas de investigación','Indicador IP','Auditoría'])
def filtr(x,years=None):
    x=x[x['AÑO'].isin(ys if years is None else years)]
    for c,v in filters.items():
        if v:x=x[x[c].isin(v)]
    return x
v=filtr(u if mode.startswith('Publicaciones') else p); vp=filtr(p); vu=filtr(u)
def chart(x,cols,title,line=False):
    if x.empty:st.info('Sin datos para '+title);return
    g=x.groupby(cols,dropna=False).size().reset_index(name='Cantidad'); fn=px.line if line else px.bar
    fig=fn(g,x=cols[0],y='Cantidad',color=cols[1] if len(cols)>1 else None,title=title,color_discrete_sequence=GREEN,**({'markers':True} if line else {}));fig.update_layout(xaxis_title=None);st.plotly_chart(fig,use_container_width=True)
def table(x,name):
    cols=[c for c in ['AÑO','DOCENTE','FACULTAD','CARRERA','SEDE','VINCULACION','AUTOR_COAUTOR','TITULO','CATEGORIA','BASE_INDEXADA','CUARTIL','DOI','LINK_PUBLICACION','ATRIBUCION','COMPONENTE','TOTAL_CAPITULOS','TITULO_LIBRO','ISBN_LIBRO_FUENTE','TIPO_DOCUMENTAL','ESTADO_TOTAL_CAPITULOS','FUENTE_VERIFICACION_CAPITULOS','PESO_BASE','PESO_FINAL'] if c in x]; out=x[cols];st.dataframe(out,use_container_width=True,hide_index=True);st.download_button('Descargar '+name,out.to_csv(index=False,sep=';').encode('utf-8-sig'),name+'.csv',key=name)
if page=='Resumen':
    st.subheader('Resumen general de la Universidad por tipo de publicación')
    st.caption('Publicaciones únicas con afiliación UAE. Respeta los años de visualización; no aplica filtros de facultad, carrera, sede, vinculación ni bibliográficos.')
    _, institucional = atribuir(d[d.FILIACION.eq('SI')])
    institucional = institucional[institucional['AÑO'].isin(ys)]
    resumen = institucional.groupby('CATEGORIA').size().rename('Publicaciones').reset_index().sort_values('Publicaciones',ascending=False)
    resumen['Porcentaje'] = (100*resumen.Publicaciones/max(1,len(institucional))).round(2)
    st.metric('Total institucional de publicaciones únicas',len(institucional))
    if not resumen.empty:
        fig=px.bar(resumen,x='Publicaciones',y='CATEGORIA',orientation='h',text='Publicaciones',color_discrete_sequence=[GREEN[0]])
        fig.update_layout(yaxis={'categoryorder':'total ascending'},yaxis_title=None,xaxis_title='Publicaciones únicas')
        st.plotly_chart(fig,use_container_width=True)
        st.dataframe(resumen,hide_index=True,use_container_width=True)
        st.download_button('Descargar resumen institucional',resumen.to_csv(index=False,sep=';').encode('utf-8-sig'),'resumen_institucional.csv')
        chart(institucional,['AÑO','CATEGORIA'],'Producción institucional por año y tipo')
    else: st.info('Sin publicaciones en los años seleccionados.')
    st.subheader('Resumen según filtros seleccionados')
    for col,(label,val) in zip(st.columns(4),[('Publicaciones únicas atribuidas',len(vu)),('Participaciones',len(vp)),('Docentes con producción',vp.CEDULA.nunique()),('Registros fuente filtrados',len(filtr(base)))]):col.metric(label,val)
    chart(v,['AÑO','VINCULACION'],'Producción anual');chart(v,['FACULTAD','CATEGORIA'],'Tipo de publicación por facultad');chart(v,['MES','CATEGORIA'],'Tendencia mensual',True)
elif page=='Facultades y carreras':
    chart(v,['FACULTAD','VINCULACION'],'Producción por facultad');chart(v,['CARRERA','CATEGORIA'],'Tipos por carrera');chart(v,['SEDE','CATEGORIA'],'Producción por sede');chart(v,['AÑO','FACULTAD'],'Tendencia por facultad',True)
    if not vp.empty:st.dataframe(vp.groupby(['FACULTAD','CARRERA']).CEDULA.nunique().rename('Docentes con producción').reset_index(),hide_index=True)
elif page=='Docentes':
    q=st.text_input('Buscar docente');table(vp[vp.DOCENTE.str.contains(q,case=False,regex=False)],'participaciones')
elif page=='Calidad científica':
    chart(v,['BASE_INDEXADA'],'Bases de indexación');chart(v,['AÑO','CUARTIL'],'Cuartiles por año'); h=v[v.CUARTIL.isin(['Q1','Q2','Q3','Q4'])].groupby(['CUARTIL','AÑO']).size().unstack(fill_value=0)
    if not h.empty:st.plotly_chart(px.imshow(h,text_auto=True,color_continuous_scale='Greens',title='Mapa de calor por cuartil'),use_container_width=True)
    chart(v,['MES','BASE_INDEXADA'],'Evolución por indexación',True)
elif page=='Líneas de investigación':
    for c in (['AREA_INVESTIGACION_2026','LINEA_INVESTIGACION_2026','CODIGO_UNESCO_2026','ESTADO_CLASIFICACION','CAMPO_AMPLIO','CAMPO_ESPECIFICO'] if 'AREA_INVESTIGACION_2026' in v else ['LINEA_INVESTIGACION','SUBLINEA_INVESTIGACION','CAMPO_AMPLIO','CAMPO_ESPECIFICO']):
        if c in v:chart(v,[c],c.replace('_',' ').title())
elif page=='Indicador IP':
    st.caption('Indicador de producción académica calculado con base en los registros institucionales y los parámetros de ponderación configurados según el modelo CACES 2023. El resultado depende del período de evaluación y de la información docente ingresada.')
    cy=st.multiselect('Periodo de cálculo (tres años concluidos)',years,default=[y for y in years if y<pd.Timestamp.today().year][-3:]); inter=st.checkbox('Simular componente intercultural hasta 21%',False)
    if len(cy)!=3 or any(y>=pd.Timestamp.today().year for y in cy):st.warning('El periodo no corresponde a tres años concluidos.')
    # Indicador siempre afiliado; atribución global antes de filtros.
    _,iu=atribuir(d[d.FILIACION.eq('SI')]); calc=ponderar(filtr(iu,cy),inter=inter)
    estimados=calc[calc.COMPONENTE.eq('LCL estimado (0,10)')]
    discrepancias=calc[calc.COMPONENTE.eq('LCL discrepancia ISBN')]
    actas=calc[calc.COMPONENTE.eq('Proceedings: indexación pendiente')]
    if not estimados.empty:
        st.info(f'{len(estimados)} capítulos sin total válido: factor estimado 0,10; aporte {estimados.PESO_BASE.sum():.2f}. No equivale a una ponderación verificada.')
        with st.expander('Capítulos con factor estimado'):table(estimados,'capitulos_estimados')
    if not discrepancias.empty:
        st.warning(f'{len(discrepancias)} capítulos con totales contradictorios por ISBN: se conserva el valor registrado, pendiente de revisión.')
        with st.expander('Discrepancias bibliográficas'):table(discrepancias,'discrepancias_isbn')
    if not actas.empty:
        st.warning(f'{len(actas)} proceedings verificados sin indexación Scopus registrada: no ponderados.')
        with st.expander('Proceedings pendientes de indexación'):table(actas,'actas_pendientes')
    st.caption('Ingrese personal del mismo ámbito de sede/facultad/carrera y último año del periodo. Los filtros bibliográficos también afectan el numerador: retire esos filtros para un cálculo integral.')
    cols=st.columns(4); ns=[cols[i].number_input(k,min_value=0,step=1) for i,k in enumerate(['TC nombramiento','MT nombramiento','TC ocasional','MT ocasional'])]; den=[ns[0]+.5*ns[1],ns[2]+.5*ns[3]]; den.append(sum(den)); groups=[calc[calc.VINCULACION.eq('NOMBRAMIENTO')],calc[calc.VINCULACION.eq('OCASIONAL')],calc]
    for c,g,n,t in zip(st.columns(3),groups,den,['Nombramiento','Ocasional','Total']):
        num=g.PESO_FINAL.sum(); c.metric(t,f'{num/n:.3f}' if n else 'Sin denominador');c.caption(f'Numerador {num:.2f} | Denominador {n:.2f}')
        if n:
            val=num/n; c.plotly_chart(go.Figure(go.Indicator(mode='gauge+number',value=val,gauge={'axis':{'range':[0,max(2,val)]},'bar':{'color':'#1B5E20'},'steps':[{'range':[0,.5],'color':'#ef9a9a'},{'range':[.5,1],'color':'#ffe082'},{'range':[1,1.5],'color':'#c5e1a5'},{'range':[1.5,max(2,val)],'color':'#81c784'}]})).update_layout(height=230,margin=dict(l=20,r=20,t=25,b=10)),use_container_width=True,key=t)
    st.dataframe(calc.groupby(['FACULTAD','CARRERA','COMPONENTE']).PESO_FINAL.sum().reset_index(),hide_index=True);table(calc,'detalle_IP')
else:
    st.write('Posibles duplicidades por docente y publicación, conservadas en la fuente.'); dup=base[base.duplicated(['CEDULA','CLAVE'],keep=False)];table(dup,'duplicidades');st.write('Atribuciones que requieren revisión');table(vu[vu.AUTORES_REGISTRADOS.ne(1)],'atribucion');st.write('DOI no reconocidos o vacíos');table(filtr(base[base.DOI_VALIDO.eq('')]),'doi_revision')
