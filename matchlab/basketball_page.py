"""Streamlit page for API-Sports Basketball."""
import os,json
from datetime import datetime
from zoneinfo import ZoneInfo
import pandas as pd
import streamlit as st
from sports_core import DB
from api_sports_basketball import (fetch,parse_dashboard,upsert_games,games,league_label,store_odds,raw_odds,odds_table,FINAL)

def accept_games(data):
    n,errors=upsert_games(data,DB)
    st.success(f"{n:,} maç işlendi. Tekrarlanan maç ID'leri mevcut kayıtla birleştirilir.")
    if errors:st.dataframe(pd.DataFrame(errors,columns=["Maç ID","Hata"]),hide_index=True)
def render_basketball():
    st.header("API-Sports Basketball")
    st.caption("Fikstür, dönemsel sezon arşivi, sonuçlar, çeyrek skorları ve sağlayıcı oran kesitleri.")
    key=st.session_state.get('bbkey','')
    st.caption("Anahtar yalnızca yerel oturumda kullanılır. API çağrıları butonla yapılır.")
    mode=st.radio("Veri alma yöntemi",["Günlük fikstür","Lig / sezon arşivi","Dashboard dosyası"],horizontal=True)
    if mode=="Günlük fikstür":
        day=st.date_input("Türkiye tarihi",datetime.now(ZoneInfo("Europe/Istanbul")).date(),key="bb_fetch_day")
        if st.button("Günlük maçları çek",type="primary"):
            try:
                data,remaining=fetch(key,"games",date=str(day),timezone="Europe/Istanbul")
                accept_games(data);st.caption(f"Günlük kalan istek: {remaining}")
            except Exception as e:st.error(str(e))
    elif mode=="Lig / sezon arşivi":
        st.caption("Tek lig + tek sezon sorgusu; varsa API planının erişime izin verdiği maçlar alınır.")
        if st.button("API lig listesini getir"):
            try:
                result,rem=fetch(key,"leagues")
                leagues=result["response"];items={}
                for item in leagues:
                    if item.get("id") is not None:
                        c=item.get("country") or {};items[int(item["id"])]=f"{c.get('name','')} / {item.get('name','')} [{item['id']}]"
                st.session_state["bb_league_catalog"]=items
                st.caption(f"{len(items)} lig; kalan istek: {rem}")
            except Exception as e:st.error(str(e))
        local=games(DB);catalog={int(r["league_id"]):league_label(r) for r in local.to_dict("records")}
        catalog.update(st.session_state.get("bb_league_catalog",{}))
        modeid=st.radio("Lig seçimi",["Listeden","ID ile"],horizontal=True) if catalog else "ID ile"
        league=st.selectbox("Lig",sorted(catalog,key=lambda k:catalog[k]),format_func=lambda k:catalog[k]) if modeid=="Listeden" else st.number_input("API lig ID",min_value=1,value=12,step=1)
        season=st.text_input("Sezon kodu",value="2025-2026",help="Örnek NBA 2025-2026. Bazı liglerde yalnızca yıl kullanılır.")
        if st.button("Sezon maçlarını arşivle",type="primary"):
            try:
                data,rem=fetch(key,"games",league=int(league),season=season)
                accept_games(data);st.caption(f"Kalan istek: {rem}")
            except Exception as e:st.error(str(e))
    else:
        st.caption("API-Sports Live Tester yanıtı (.txt) veya standart JSON (.json). İlave API isteği yapmaz.")
        file=st.file_uploader("Dashboard yanıtını yükle",type=["txt","json"],key="bb_dashboard")
        if file and st.button("Yanıtı içe aktar",type="primary"):
            try:accept_games(parse_dashboard(file.getvalue().decode("utf-8-sig")))
            except Exception as e:st.error(str(e))
    d=games(DB)
    st.divider();st.subheader("Basketbol arşivi")
    if d.empty:st.info("Önce fikstür veya arşiv yükle.");return
    x,y,z=st.columns(3);x.metric("Maç kimliği",len(d));y.metric("Tamamlanmış",int(d.status.isin(FINAL).sum()));z.metric("Lig",d.league_id.nunique())
    d["TR tarihi / saati"]=pd.to_datetime(d.start,utc=True).dt.tz_convert("Europe/Istanbul").dt.strftime("%Y-%m-%d %H:%M")
    d["Organizasyon"]=d.apply(league_label,axis=1)
    f1,f2,f3=st.columns(3)
    dates=f1.selectbox("Tarih",["Tümü"]+sorted(d["TR tarihi / saati"].str[:10].unique(),reverse=True))
    leagues=f2.selectbox("Organizasyon",["Tümü"]+sorted(d["Organizasyon"].unique()))
    statuses=f3.selectbox("Durum",["Tümü"]+sorted(d.status.unique()))
    filtered=d.copy()
    if dates!="Tümü":filtered=filtered[filtered["TR tarihi / saati"].str.startswith(dates)]
    if leagues!="Tümü":filtered=filtered[filtered["Organizasyon"]==leagues]
    if statuses!="Tümü":filtered=filtered[filtered.status==statuses]
    cols=["game_id","TR tarihi / saati","Organizasyon","season","home","away","status","home_score","away_score"]
    st.dataframe(filtered[cols].rename(columns={"game_id":"Maç ID","season":"Sezon","home":"Ev","away":"Dep.","status":"Durum","home_score":"Ev sayı","away_score":"Dep. sayı"}),hide_index=True,use_container_width=True)
    st.download_button("Filtreli veriyi CSV indir",filtered.drop(columns="raw_json").to_csv(index=False).encode("utf-8-sig"),"basketball_archive.csv")
    if filtered.empty:return
    st.subheader("Maç ayrıntısı")
    gid=st.selectbox("Maç",list(filtered.game_id),format_func=lambda v: f"{filtered.loc[filtered.game_id==v,'home'].iloc[0]} – {filtered.loc[filtered.game_id==v,'away'].iloc[0]} · #{v}")
    g=filtered[filtered.game_id==gid].iloc[0]
    h,a=st.columns(2);h.metric(g.home,"—" if pd.isna(g.home_score) else int(g.home_score));a.metric(g.away,"—" if pd.isna(g.away_score) else int(g.away_score))
    st.caption(f"Durum: {g.status} · Kayıt alım zamanı: {g.observed} UTC. Sonuçlar yalnızca FT/AOT durumunda tarihsel analize girer.")
    if g.league_id==116 or all(g[k]==0 for k in ("hq1","hq3","aq1","aq3")):
        q=pd.DataFrame({"Periyot":["İlk yarı","İkinci yarı","Uzatma"],g.home:[g.hq2,g.hq4,g.hot],g.away:[g.aq2,g.aq4,g.aot]})
    else:
        q=pd.DataFrame({"Periyot":["Q1","Q2","Q3","Q4","Uzatma"],g.home:[g.hq1,g.hq2,g.hq3,g.hq4,g.hot],g.away:[g.aq1,g.aq2,g.aq3,g.aq4,g.aot]})
    if q.iloc[:,1:].notna().any().any():st.dataframe(q,hide_index=True);st.bar_chart(q.set_index("Periyot"))
    st.markdown("**Sağlayıcının oran verisi**")
    st.caption("İzinli tek maç çağrısı. Henüz market kapsamı/uzatma kuralları doğrulanmadığından ham veriler ayrı saklanır; geçmiş frekans motoruna otomatik girmez.")
    if st.button("Seçili maçın oranlarını getir"):
        try:
            data,rem=fetch(key,"odds",game=int(gid))
            n=store_odds(data,DB);st.success(f"{n} oran yanıtı saklandı. Kalan istek: {rem}")
        except Exception as e:st.error(str(e))
    previous=raw_odds(DB,gid)
    if not previous.empty:
        table=odds_table(previous)
        if not table.empty:st.dataframe(table,hide_index=True);st.download_button("Ham oran tablosunu indir",table.to_csv(index=False).encode("utf-8-sig"),f"odds_{gid}.csv")
        with st.expander("Ham API yanıtı (son kayıt)"):st.json(json.loads(previous.iloc[0].raw_json))
    else:st.info("Bu maç için yerel oran kaydı yok.")
