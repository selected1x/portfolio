from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import os
import pandas as pd
import streamlit as st
from sports_core import *
from odds_provider import leagues,current

HERE=Path(__file__).parent
LABELS={"basketball":"Basketbol","football":"Futbol","tennis":"Tenis","icehockey":"Buz hokeyi","volleyball":"Voleybol","handball":"Hentbol","baseball":"Beyzbol","americanfootball":"Amerikan futbolu","rugby":"Ragbi","cricket":"Kriket","tabletennis":"Masa tenisi","badminton":"Badminton","mma":"MMA","boxing":"Boks","esports":"E-spor","other":"Diğer"}
def show_import():
    st.header("Veri aktarımı")
    st.caption("Bir satır bir maç + bir oran kesiti. Skor boşsa fikstür olarak alınır. Sadece kullanım hakkın olan dosyaları içe aktar.")
    st.download_button("CSV şablonu",pd.DataFrame(columns=FIELDS).to_csv(index=False).encode(),"matchlab_schema.csv")
    file=st.file_uploader("CSV / Excel / Parquet",type=["csv","xlsx","parquet"])
    if not file:return
    try:
        if file.name.endswith(".xlsx"): raw=pd.read_excel(file)
        elif file.name.endswith(".parquet"):raw=pd.read_parquet(file)
        else:raw=pd.read_csv(file,sep=None,engine="python",encoding="utf-8-sig")
    except Exception as e:st.error(f"Dosya okunamadı: {e}");return
    st.dataframe(raw.head(10),hide_index=True)
    a,b,c=st.columns(3)
    sport=a.selectbox("Varsayılan spor",SPORTS,format_func=lambda x:LABELS[x]); league=b.text_input("Varsayılan lig"); source=c.text_input("Veri sağlayıcısı")
    a,b,c=st.columns(3)
    book=a.text_input("Varsayılan oran kaynağı");phase=b.selectbox("Zaman kesiti",["unknown","opening","closing","prematch"]);scope=c.selectbox("Skor kapsamı",["full_game","regulation","first_half","first_quarter","second_quarter","third_quarter","fourth_quarter","sets"])
    tz=st.selectbox("Dosyadaki saat dilimi (saat dilimi belirtilmemişse)",["Europe/Istanbul","UTC","America/New_York","Europe/London"]);dayfirst=st.checkbox("Gün/ay/yıl tarih biçimi",True)
    st.markdown("**Kolon eşleştirme**")
    mapping={}; opts=["—"]+list(raw.columns)
    for i in range(0,len(FIELDS),3):
        cols=st.columns(3)
        for j,f in enumerate(FIELDS[i:i+3]):
            match=next((x for x in [f]+ALIASES.get(f,[]) if x in raw.columns),"—")
            mapping[f]=cols[j].selectbox(f,opts,index=opts.index(match),key="map_"+f)
    if st.button("Doğrula ve veritabanına kaydet",type="primary"):
        df=pd.DataFrame({k:raw[v] for k,v in mapping.items() if v!="—"},index=raw.index)
        n,err=import_rows(df,dict(sport=sport,league=league,source=source,bookmaker=book,phase=phase,scope=scope),tz,dayfirst)
        st.success(f"{n:,} geçerli satır işlendi (tekrarlı kayıtlar birleştirilir).")
        if err:st.warning(f"{len(err):,} satır reddedildi.");st.dataframe(pd.DataFrame(err,columns=["Satır","Neden"]));st.download_button("Hata raporu",pd.DataFrame(err,columns=["Satır","Neden"]).to_csv(index=False).encode(),"import_errors.csv")
def api_page():
    provider=st.radio("Veri sağlayıcısı",["API-Sports Basketball","The Odds API"],horizontal=True)
    if provider=="API-Sports Basketball":
        from basketball_page import render_basketball
        render_basketball()
        return
    st.header("Güncel fiyat akışı")
    st.caption("The Odds API • izinli API • çağrı yalnızca düğmeye basıldığında yapılır. Kaynak kapsamında olan, henüz başlamamış maçlar.")
    key=st.text_input("API anahtarı",type="password",value=os.getenv("ODDS_API_KEY",""))
    if st.button("Aktif sporları ve ligleri listele"):
        try:st.session_state["odds_leagues"]=leagues(key)
        except Exception as e:st.error(str(e))
    ls=st.session_state.get("odds_leagues",{})
    sport=st.selectbox("Lig",list(ls),format_func=lambda x:ls[x]) if ls else st.text_input("Lig anahtarı",value="basketball_nba")
    region=st.selectbox("Bookmaker bölgesi",["eu","us","uk","au"])
    if st.button("Fikstür ve oranları getir",type="primary"):
        if not key:st.warning("Anahtar gerekli.");return
        try:
            df,remaining=current(key,sport,region)
            n,err=import_rows(df)
            st.success(f"{n} satır işlendi. Kalan API kredisi: {remaining}")
            st.dataframe(df,hide_index=True)
            if err:st.warning(f"{len(err)} satır doğrulamadan geçemedi.");st.dataframe(pd.DataFrame(err,columns=["Satır","Neden"]))
        except Exception as e:st.error(str(e))
def research(df,sport):
    st.header("Günün bülteni")
    day=st.date_input("Türkiye tarihi",datetime.now(ZoneInfo("Europe/Istanbul")).date())
    d=df[df.sport==sport].copy()
    if d.empty:st.info("Bu spor için kayıt yok. Veri aktarımı veya API sayfasından başlayabilirsin.");return
    d=d[(pd.to_datetime(d.start,utc=True).dt.tz_convert("Europe/Istanbul").dt.date==day)&d.home_score.isna()]
    # Prevent stale provider fixtures from being displayed as yet-to-start.
    d=d[(d.source!="API-Sports Basketball") | (pd.to_datetime(d.start,utc=True)>pd.Timestamp.now(tz="UTC"))]
    if d.empty:st.info("Seçili tarihte henüz skoru olmayan fikstür kaydı yok.");return
    league=st.selectbox("Lig",sorted(d.league.unique()));d=d[d.league==league]
    d=d.sort_values("snapshot").drop_duplicates(["start","home","away","source","bookmaker","scope","phase","total_line","home_handicap"],keep="last")
    display=d[["start","home","away","bookmaker","scope","home_odds","away_odds","total_line","over_odds","under_odds","home_handicap"]].copy()
    display["start"]=pd.to_datetime(display.start,utc=True).dt.tz_convert("Europe/Istanbul").dt.strftime("%H:%M")
    st.dataframe(display,hide_index=True,use_container_width=True)
    idx=st.selectbox("Maç ve kaynak seç",d.index,format_func=lambda i:f"{d.loc[i,'home']} – {d.loc[i,'away']} | {d.loc[i,'bookmaker'] or 'skor kaynağı'} | {d.loc[i,'scope']} | {d.loc[i,'total_line']}")
    t=d.loc[idx]; st.subheader(f"{t.home} — {t.away}")
    st.caption(f"{t.league} · {t.source} · {t.bookmaker} · {t.phase} · {t.scope} · kesit: {t.snapshot or 'bilinmiyor'}")
    tabs=st.tabs(["Takım formu","Tarihsel oran karşılaştırması","Veri kapsamı"])
    with tabs[0]:
        history=completed(df,t)
        cols=st.columns(2)
        for col,team in zip(cols,[t.home,t.away]):
            with col:
                st.markdown(f"**{team}**"); f=form(history,team)
                if f.empty:st.info("Geçmiş sonuç yok / takım adı eşleşmedi.");continue
                st.caption(f"Son {len(f)} maç • aynı lig ve skor kapsamı")
                a,b=st.columns(2);a.metric("Ortalama attı",f"{f['attı'].mean():.1f}");b.metric("Ortalama yedi",f"{f['yedi'].mean():.1f}")
                st.line_chart(f[["attı","yedi"]].iloc[::-1].reset_index(drop=True))
                st.dataframe(f[["start","home","away","home_score","away_score"]],hide_index=True)
    with tabs[1]:
        market=st.radio("Piyasa",["winner","total","spread"],format_func=lambda m:{"winner":"Maç sonucu","total":"Toplam skor","spread":"Handikap"}[m],horizontal=True)
        st.caption("Sonuçlar geçmiş frekanslardır; tahmin, güvence veya bahis önerisi değildir. Başlangıç gününden önceki maçlar kullanılır.")
        history=completed(df,t); src=t.source; book=t.bookmaker; phase=t.phase
        comp=t.copy()
        if st.checkbox("Farklı tarihsel kaynak/kesit seç (karşılaştırılabilirliği kendin doğrula)"):
            options=sorted(set(zip(history.source,history.bookmaker,history.phase)))
            if not options:st.info("Tarihsel kayıt yok.");return
            src,book,phase=st.selectbox("Arşiv kaynağı",options,format_func=lambda x:" / ".join(x))
            comp["source"],comp["bookmaker"],comp["phase"]=src,book,phase
            st.warning("Sağlayıcı ve oran kesiti ayrımı sonuçları etkileyebilir.")
        price_keys={"winner":["home_odds","away_odds"],"total":["over_odds","under_odds"],"spread":["home_spread_odds","away_spread_odds"]}[market]
        if market=="winner" and pd.notna(t.draw_odds):price_keys+=["draw_odds"]
        if all(pd.notna(t[k]) for k in price_keys):
            implied={k:1/float(t[k]) for k in price_keys};mass=sum(implied.values())
            st.caption(f"Ham örtük olasılık toplamı: {mass:.1%}. Aşağıdaki oranlar oransal normalizasyonla hesaplanır; gerçek olasılık tahmini değildir.")
            st.dataframe(pd.DataFrame([{"Alan":k,"Decimal oran":t[k],"Normalize örtük olasılık":f"{v/mass:.1%}"} for k,v in implied.items()]),hide_index=True)
        tol=st.slider("Her decimal oran için tolerans ±",0.,.5,.1,.01)
        lt=st.slider("Çizgi toleransı ±",0.,20.,0.,.5) if market!="winner" else 0
        if sport in ("tennis","mma","boxing","esports","other") and market!="winner":
            st.warning("Bu sporun özel skor/settlement kuralları bu sürümde doğrulanmadı.");return
        matched=profile(df,comp,market,tol,lt);counts=outcomes(matched,t,market);n=len(matched)
        st.metric("Eşleşen benzersiz geçmiş maç",n)
        if n:
            st.bar_chart(pd.Series({k:v/n for k,v in counts.items()},name="Geçmiş frekans"))
            st.dataframe(pd.DataFrame([{"Sonuç":k,"Adet":v,"Frekans":f"{v/n:.1%}"} for k,v in counts.items()]),hide_index=True)
            if sport=="basketball":st.metric("Ortalama toplam sayı",f"{(matched.home_score+matched.away_score).mean():.1f}")
            if n<30:st.warning("Örneklem küçük; frekanslar oynak olabilir.")
            st.dataframe(matched.drop(columns=["id","_game"],errors="ignore"),hide_index=True)
            st.download_button("Eşleşmeleri CSV indir",matched.to_csv(index=False).encode("utf-8-sig"),"historical_matches.csv")
        else:st.info("Karşılaştırılabilir oranlı ve sonuçlu kayıt bulunamadı. Arşiv kaynağını, ligi, kapsamı ve kesiti kontrol et.")
    with tabs[2]:
        st.write("Arşiv kayıtları:",len(completed(df,t)))
        st.write("Ham oran alanları:",t[ODDS].dropna().to_dict())
        st.info("Takım adları ve lig isimleri kaynaklar arasında otomatik eşleştirilmez. Uzatma dahil/hariç ve periyot kapsamı manuel doğrulanır.")
