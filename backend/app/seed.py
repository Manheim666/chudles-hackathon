"""Seed departments, executors and FICTIONAL sample documents.

Sample documents carry is_sample=True and their routing decisions are labelled
model_name="nümunə (seed)". They are mock data so the screens aren't empty on first run,
not model output. Their latency is left at 0, so "Orta emal vaxtı" only ever shows real
measurements. Run `python -m app.seed --reset` to start over.

All people, companies and letters below are invented. Three of the letters come with a
scanned / photographed image (app/seed_assets) so the "Orijinal" view has something to show.
"""
import shutil
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import yaml
from sqlalchemy import inspect, select

from .config import settings
from .db import Base, SessionLocal, engine
from .models import Assignment, AuditEvent, Correction, Department, Document, Executor, RoutingDecision

ASSETS = Path(__file__).parent / "seed_assets"

TAXONOMY = Path(__file__).resolve().parents[2] / "taxonomy.yaml"

STAFF = {
    "KADRLAR": ("işə qəbul, ezamiyyət, staj, arayış", "Günay Kərimova", "#2F7030",
                [("Günay Kərimova", "kadr mütəxəssisi")]),
    "TEDRIS": ("cədvəl, imtahan, tədris planı, tələbə, təqaüd", "Fərid Abbasov", "#7A5A12",
               [("Fərid Abbasov", "dispetçer"), ("Aynur Həsənli", "metodist")]),
    "QEBUL": ("qəbul, bakalavr, magistratura, attestat", "Lalə Məmmədova", "#0F6E75",
              [("Lalə Məmmədova", "komissiyanın katibi")]),
    "UMUMI": ("sorğu, təklif, dəvət, təmir, təsərrüfat", "Rəşad Quliyev", "#A04A12",
              [("Məleykə Abbaszadə", "mühəndis"), ("Rəşad Quliyev", "təsərrüfat müdiri")]),
    "BEYNELXALQ": ("mübadilə, xarici, beynəlxalq, konfrans", "Nicat Rzayev", "#A8326A",
                   [("Nicat Rzayev", "beynəlxalq əlaqələr üzrə mütəxəssis")]),
    "ELM": ("elmi, tədqiqat, dissertasiya, qrant", "Tural Səfərov", "#5B3FA0",
            [("Tural Səfərov", "elmi katib")]),
    "MALIYYE": ("büdcə, ödəniş, köçürmə, hesab-faktura", "Orxan Əliyev", "#1E5A9C",
                [("Səbinə Quliyeva", "baş mütəxəssis"), ("Orxan Əliyev", "iqtisadçı"), ("Kamran Nəsirov", "mühasib")]),
}

M, TI, E, MU, K, T, TH = "MALIYYE", "TEDRIS", "ELM", "MALIYYE", "KADRLAR", "UMUMI", "TEDRIS"

# day: days ago (0 = today). at: "HH:MM" for earlier days, or minutes ago for today.
# status: pending_review | routed (AI) | sent (clerk). final: department the clerk chose instead.
SAMPLES = [
    # ---- six days ago ----
    dict(day=6, at="10:30", sender="Tələbə Həmkarlar Komitəsi", type="Müraciət", title="Yataqxanada internet bağlantısının yaxşılaşdırılması",
         urg="Adi", dl=4, src="email", out="THK-031",
         text="Tələbə işləri üzrə prorektora\n\nHörmətli prorektor,\n\n1 və 2 saylı yataqxanalarda internet bağlantısı axşam saatlarında demək olar ki, işləmir. "
              "Tələbələr onlayn dərslərə və tapşırıqlara qoşula bilmirlər. Yataqxanalarda simsiz şəbəkənin gücləndirilməsini xahiş edirik.\n\nHörmətlə,\nKomitənin sədri",
         ev=["yataqxanalarda internet bağlantısı", "Tələbələr", "simsiz şəbəkənin gücləndirilməsini"],
         votes=[T, TI, T, TI, T], status="sent", final=TI,
         derk="M. Abbaszadə — yataqxanalarda şəbəkə avadanlığını yoxlayıb təklif hazırlayın.",
         final_derk="A. Həsənli — İT bölməsi ilə birlikdə yataqxanalarda internet probleminin həlli üzrə tədbir planı hazırlayın."),
    dict(day=6, at="15:00", sender="Riyaziyyat kafedrası", type="Daxili məktub", title="Əməkdaşların məzuniyyət cədvəlinin təsdiqi",
         urg="Adi", dl=10, src="eds", out="RK-12",
         text="Kadrlar şöbəsinə\n\nKafedra əməkdaşlarının gələn il üçün məzuniyyət cədvəli əlavə olunur. "
              "Cədvəlin təsdiq edilməsini və müvafiq əmrin hazırlanmasını xahiş edirik.\n\nKafedra müdiri",
         ev=["məzuniyyət cədvəli", "əmrin hazırlanmasını"],
         votes=[K] * 5, status="routed", derk="G. Kərimova — cədvəli yoxlayıb məzuniyyət əmrinin layihəsini hazırlayın."),
    # ---- five days ago ----
    dict(day=5, at="09:20", sender="Şərq Bank ASC", type="Bildiriş", title="Əmək haqqı layihəsi üzrə bank bildirişi",
         urg="Orta", dl=6, src="email", out="ŞB-5521",
         text="Universitetin mühasibatlığına\n\nƏmək haqqı layihəsi çərçivəsində kart hesablarına köçürmələrin yeni qaydası barədə məlumat veririk. "
              "Növbəti aydan etibarən köçürmə reyestri elektron imza ilə təqdim edilməlidir.\n\nHörmətlə,\nKorporativ xidmətlər şöbəsi",
         ev=["Əmək haqqı layihəsi", "köçürmələrin", "köçürmə reyestri"],
         votes=[MU] * 5, status="routed", derk="K. Nəsirov — yeni köçürmə qaydasını nəzərə alıb reyestrin formasını yeniləyin."),
    dict(day=5, at="11:15", sender="Tofiq Əhmədov", type="Şikayət", title="Auditoriyada proyektorun nasazlığı",
         urg="Adi", dl=3, src="upload", out=None,
         text="Təsərrüfat şöbəsinə\n\nBaş korpusun 214 saylı auditoriyasında proyektor iki həftədir işləmir. "
              "Mühazirələr slaydsız keçirilir. Avadanlığın təmir edilməsini və ya dəyişdirilməsini xahiş edirəm.\n\nTofiq Əhmədov, baş müəllim",
         ev=["proyektor iki həftədir işləmir", "Avadanlığın təmir edilməsini"],
         votes=[T, TH, T, T, T], status="sent", derk="M. Abbaszadə — 214 saylı auditoriyada proyektoru yoxlayıb təmir edin."),
    dict(day=5, at="14:40", sender="Elmi Şura katibliyi", type="Daxili məktub", title="Doktorantura qəbulu üzrə sənədlərin təqdimi",
         urg="Orta", dl=9, src="eds", out="EŞ-44",
         text="Elmi işlər üzrə prorektora\n\nDoktorantura və dissertantura qəbulu üzrə iddiaçıların sənədləri qəbul edilmişdir. "
              "Sənədlərin elmi şuraya təqdim olunması üçün siyahının təsdiqini xahiş edirik.\n\nElmi katib",
         ev=["Doktorantura", "elmi şuraya təqdim olunması"],
         votes=[E] * 5, status="routed", derk="T. Səfərov — iddiaçıların siyahısını yoxlayıb elmi şuranın gündəliyinə daxil edin."),
    # ---- four days ago ----
    dict(day=4, at="10:05", sender="Orxan Talıbov", type="Ərizə", title="Dərs cədvəlində dəyişiklik edilməsi xahişi",
         urg="Adi", dl=5, src="upload", out=None,
         text="Tədris hissəsinə\n\nMən, Kompüter elmləri ixtisasının 2-ci kurs tələbəsi, çərşənbə günü iki dərsin eyni saata düşdüyünü bildirirəm. "
              "Dərs cədvəlində dəyişiklik edilməsini xahiş edirəm.\n\nOrxan Talıbov",
         ev=["iki dərsin eyni saata düşdüyünü", "Dərs cədvəlində dəyişiklik"],
         votes=[TH, TI, TH, TH, TH], status="sent", derk="F. Abbasov — cədvəldəki üst-üstə düşməni aradan qaldırıb tələbəyə məlumat verin."),
    dict(day=4, at="12:30", sender="Akkreditasiya Komissiyası", type="Sorğu", title="Tədris planlarının akkreditasiya üçün təqdim olunması",
         urg="Təcili", dl=2, src="email", out="AK-219",
         text="Universitetin rektoruna\n\nİnstitusional akkreditasiya prosesi çərçivəsində bakalavriat səviyyəsi üzrə tədris planlarının və "
              "fənn proqramlarının on gün ərzində təqdim olunmasını xahiş edirik.\n\nKomissiyanın sədri",
         ev=["tədris planlarının", "fənn proqramlarının"],
         votes=[TH] * 5, status="routed", derk="F. Abbasov — tədris planlarını və fənn proqramlarını toplayıb komissiyaya təqdim edin."),
    dict(day=4, at="15:50", sender="Nəqliyyat Xidməti MMC", type="Hesab-faktura", title="Tələbə avtobuslarının icarəsi üzrə ödəniş",
         urg="Adi", dl=4, src="email", out="NX-0778",
         text="Universitetin mühasibatlığına\n\nNoyabr ayında tələbələrin daşınması üçün icarəyə verilmiş avtobuslara görə hesab-faktura № NX-0778 əlavə olunur. "
              "Ödənişin müqaviləyə uyğun olaraq köçürülməsini xahiş edirik.\n\nDirektor",
         ev=["hesab-faktura № NX-0778", "Ödənişin", "köçürülməsini"],
         votes=[MU] * 5, status="routed", derk="K. Nəsirov — hesab-fakturanı müqavilə ilə tutuşdurub ödənişi icra edin."),
    # ---- three days ago ----
    dict(day=3, at="09:45", sender="Fizika fakültəsinin dekanlığı", type="Təqdimat", title="Yeni laboratoriya avadanlığının alınması üçün smeta",
         urg="Orta", dl=10, src="eds", out="FF-302",
         text="Maliyyə şöbəsinə\n\nOptika laboratoriyası üçün yeni ölçü cihazlarının alınması planlaşdırılır. "
              "Təxmini xərc smetası (14 200 manat) əlavə olunur. Vəsaitin gələn ilin büdcəsinə daxil edilməsini xahiş edirik.\n\nDekan",
         ev=["xərc smetası (14 200 manat)", "büdcəsinə daxil edilməsini"],
         votes=[M, M, T, M, MU], status="sent", derk="S. Quliyeva — smetanı yoxlayıb gələn ilin büdcə layihəsinə daxil edin."),
    dict(day=3, at="11:20", sender="Aysel Nağıyeva", type="Ərizə", title="İş stajı haqqında arayış verilməsi",
         urg="Adi", dl=5, src="phone", out=None, file="foto_arayis.jpg",
         text="Kadrlar şöbəsinə\nKimya fakültəsinin laborantı\nAysel Nağıyevadan\n\nƏrizə\n\nBank krediti üçün iş yerimdən və iş stajım haqqında arayış verilməsini xahiş edirəm.\n\nA. Nağıyeva",
         ev=["iş stajım haqqında arayış", "laborantı"],
         votes=[K] * 5, status="sent", derk="G. Kərimova — iş stajı haqqında arayışı hazırlayıb əməkdaşa təqdim edin."),
    dict(day=3, at="13:10", sender="İnşaat Servis MMC", type="Akt", title="Laboratoriya korpusunun dam örtüyünün təmiri üzrə akt",
         urg="Orta", dl=7, src="scanner", out="İS-118",
         text="Təsərrüfat şöbəsinə\n\nLaboratoriya korpusunun dam örtüyünün təmiri işləri başa çatmışdır. "
              "Görülmüş işlər üzrə təhvil-təslim aktı imzalanmaq üçün əlavə olunur.\n\nLayihə rəhbəri",
         ev=["dam örtüyünün təmiri", "təhvil-təslim aktı"],
         votes=[T, MU, T, T, T], status="sent", derk="R. Quliyev — görülmüş işləri yerində yoxlayıb aktı imzalayın."),
    dict(day=3, at="16:30", sender="Beynəlxalq əlaqələr şöbəsi", type="Daxili məktub", title="Mübadilə proqramı üzrə tələbələrin siyahısı",
         urg="Orta", dl=6, src="eds", out="BƏ-77",
         text="Tələbə işləri şöbəsinə\n\nYaz semestri üzrə tələbə mübadiləsi proqramına seçilmiş 12 tələbənin siyahısı əlavə olunur. "
              "Tələbələrin şəxsi işlərinin hazırlanmasını xahiş edirik.\n\nŞöbə müdiri",
         ev=["tələbə mübadiləsi proqramına", "Tələbələrin şəxsi işlərinin"],
         votes=[TI] * 5, status="routed", derk="A. Həsənli — seçilmiş tələbələrin şəxsi işlərini hazırlayın."),
    # ---- two days ago ----
    dict(day=2, at="10:40", sender="Universitetin Himayəçilər Şurası", type="Məktub", title="Təqaüd fonduna ianə haqqında",
         urg="Adi", dl=20, src="email", out="HŞ-09",
         text="Universitetin rektoruna\n\nHimayəçilər Şurası istedadlı tələbələr üçün təqaüd fonduna 25 000 manat ianə etməyi qərara almışdır. "
              "Vəsaitin köçürülməsi üçün bank rekvizitlərinin göndərilməsini xahiş edirik.\n\nŞuranın sədri",
         ev=["təqaüd fonduna 25 000 manat ianə", "bank rekvizitlərinin"],
         votes=[M, M, M, M, TI], status="sent", derk="O. Əliyev — ianənin qəbulu üçün rekvizitləri hazırlayıb Şuraya göndərin."),
    dict(day=2, at="12:00", sender="Kimya fakültəsinin dekanlığı", type="Təqdimat", title="Müəllimlərin ixtisasartırma kursuna göndərilməsi",
         urg="Orta", dl=11, src="eds", out="KF-56",
         text="Kadrlar şöbəsinə\n\nFakültənin beş müəlliminin yanvar ayında keçiriləcək ixtisasartırma kursuna göndərilməsi təqdim olunur. "
              "Müvafiq əmrin hazırlanmasını xahiş edirik.\n\nDekan",
         ev=["ixtisasartırma kursuna göndərilməsi", "əmrin hazırlanmasını"],
         votes=[K, K, TH, K, K], status="sent", derk="G. Kərimova — ixtisasartırma kursu üzrə əmr layihəsini hazırlayın."),
    dict(day=2, at="14:20", sender="Tələbə Gənclər Təşkilatı", type="Müraciət", title="Kitabxananın iş saatlarının uzadılması təklifi",
         urg="Adi", dl=15, src="email", out="TGT-14",
         text="Tələbə işləri üzrə prorektora\n\nİmtahan sessiyası dövründə tələbələrin müraciətlərinə əsasən oxu zalının iş saatlarının "
              "axşam 22:00-a qədər uzadılmasını təklif edirik.\n\nHörmətlə,\nTəşkilatın sədri",
         ev=["İmtahan sessiyası dövründə", "tələbələrin", "iş saatlarının"],
         votes=[TI, TI, TH, TI, TH], status="sent", final=TH,
         derk="A. Həsənli — təklifi nəzərdən keçirib rəy verin.",
         final_derk="F. Abbasov — imtahan sessiyası dövründə oxu zalının iş rejimi üzrə təklif hazırlayın."),
    dict(day=2, at="17:05", sender="Ofis Təchizat MMC", type="Hesab-faktura", title="Dəftərxana ləvazimatının çatdırılması üzrə hesab-faktura",
         urg="Adi", dl=9, src="email", out="OT-2290",
         text="Universitetin mühasibatlığına\n\nMüqaviləyə əsasən dəftərxana ləvazimatı tam həcmdə çatdırılmışdır. "
              "Hesab-faktura № OT-2290 üzrə ödənişin köçürülməsini xahiş edirik.\n\nSatış meneceri",
         ev=["Hesab-faktura № OT-2290", "ödənişin köçürülməsini"],
         votes=[MU] * 5, status="routed", derk="K. Nəsirov — çatdırılmanı anbarla tutuşdurub ödənişi icra edin."),
    # ---- yesterday ----
    dict(day=1, at="09:30", sender="Respublika Elmi Tədqiqatlar Fondu", type="Məktub", title="Elmi jurnalda nəşr üçün məqalələrin təqdimi",
         urg="Adi", dl=14, src="email", out="RETF-305",
         text="Elmi işlər üzrə prorektora\n\nFondun elmi jurnalının növbəti sayı üçün universitet əməkdaşlarının məqalələrini qəbul edirik. "
              "Məqalələrin ay sonunadək təqdim olunmasını xahiş edirik.\n\nBaş redaktor",
         ev=["elmi jurnalının", "məqalələrini"],
         votes=[E, E, TH, E, E], status="sent", derk="T. Səfərov — kafedralara məlumat verib məqalələri toplayın."),
    dict(day=1, at="10:15", sender="Vüsalə Cəfərova", type="Ərizə", title="Laborant vəzifəsinə işə qəbul haqqında ərizə",
         urg="Orta", dl=8, src="upload", out=None,
         text="Kadrlar şöbəsinə\n\nBiologiya fakültəsinin genetika laboratoriyasında boş olan laborant vəzifəsinə işə qəbul olunmağımı xahiş edirəm. "
              "Diplomun surəti və tərcümeyi-hal əlavə olunur.\n\nVüsalə Cəfərova",
         ev=["laborant vəzifəsinə işə qəbul", "tərcümeyi-hal"],
         votes=[K] * 5, status="sent", derk="G. Kərimova — sənədləri yoxlayıb müsahibə vaxtını təyin edin."),
    dict(day=1, at="11:50", sender="Mərkəzi Su Xidməti MMC", type="Bildiriş", title="Planlı su kəsintisi haqqında bildiriş",
         urg="Təcili", dl=0, src="email", out="MSX-41",
         text="Universitetin təsərrüfat şöbəsinə\n\nŞəbəkədə təmir işləri ilə əlaqədar sabah saat 10:00-dan 16:00-dək tədris korpuslarında "
              "su verilməsi dayandırılacaq. Ehtiyat su çənlərinin hazır vəziyyətə gətirilməsi tövsiyə olunur.\n\nDispetçer xidməti",
         ev=["su verilməsi dayandırılacaq", "Ehtiyat su çənlərinin"],
         votes=[T] * 5, status="routed", derk="R. Quliyev — ehtiyat su çənlərini yoxlayıb korpuslara məlumat verin."),
    dict(day=1, at="13:25", sender="Samir Rzayev", type="Ərizə", title="Ezamiyyət xərclərinin ödənilməsi",
         urg="Orta", dl=5, src="upload", out=None,
         text="Kadrlar şöbəsinə\n\nNoyabr ayında Gəncə şəhərinə elmi konfransa ezamiyyətə göndərilmişəm. "
              "Ezamiyyət əmrinin surətini və yol biletlərini əlavə edərək xərclərin ödənilməsini xahiş edirəm.\n\nSamir Rzayev, Fizika kafedrasının dosenti",
         ev=["ezamiyyətə", "yol biletlərini", "xərclərin ödənilməsini"],
         votes=[K, MU, MU, K, MU], status="pending_review",
         derk="K. Nəsirov — ezamiyyət sənədlərini yoxlayıb xərclərin ödənilməsini təmin edin."),
    dict(day=1, at="15:10", sender="Leyla Hüseynova", type="Ərizə", title="Akademik məzuniyyət üçün müraciət",
         urg="Orta", dl=9, src="upload", out=None,
         text="Tələbə işləri şöbəsinə\n\nMən, Biologiya fakültəsinin 2-ci kurs tələbəsi, səhhətimlə əlaqədar akademik məzuniyyət "
              "verilməsini xahiş edirəm. Tibbi arayış əlavə olunur.\n\nLeyla Hüseynova",
         ev=["2-ci kurs tələbəsi", "akademik məzuniyyət", "Tibbi arayış"],
         votes=[TI] * 5, status="routed", derk="A. Həsənli — ərizəni və tibbi arayışı yoxlayıb əmr layihəsini hazırlayın."),
    dict(day=1, at="16:40", sender="Günəş Kitab MMC", type="Hesab-faktura", title="Dərsliklərin çatdırılmasına görə ödəniş tələbi",
         urg="Orta", dl=5, src="email", out="GK-0912",
         text="Universitetin mühasibatlığına\n\nMüqaviləyə əsasən 320 ədəd dərslik çatdırılmışdır. Hesab-faktura № GK-0912 üzrə ödənişin "
              "müddətində bank hesabına köçürülməsini xahiş edirik.\n\nDirektor",
         ev=["Hesab-faktura № GK-0912", "ödənişin", "bank hesabına köçürülməsini"],
         votes=[MU] * 5, status="routed", derk="K. Nəsirov — hesab-fakturanı müqavilə ilə tutuşdurub ödənişi müddətində icra edin."),
    # ---- today (minutes ago) ----
    dict(day=0, at=250, sender="Tədris-metodiki şura", type="Daxili məktub", title="İmtahan sessiyasının cədvəlinin təsdiqi",
         urg="Təcili", dl=4, src="eds", out="TMŞ-08",
         text="Tədris hissəsinə\n\nQış imtahan sessiyasının cədvəli və auditoriyaların bölgüsü əlavə olunur. "
              "Cədvəlin təsdiq edilərək fakültələrə göndərilməsini xahiş edirik.\n\nŞuranın katibi",
         ev=["imtahan sessiyasının cədvəli", "auditoriyaların bölgüsü"],
         votes=[TH, TH, TH, TH, TI], status="pending_review",
         derk="F. Abbasov — cədvəli auditoriya fondu ilə tutuşdurub fakültələrə göndərin."),
    dict(day=0, at=210, sender="Kompüter Xidmət MMC", type="Hesab-faktura", title="Serverlərin texniki xidmətinə görə hesab-faktura",
         urg="Orta", dl=10, src="email", out="KX-1450",
         text="Universitetin mühasibatlığına\n\nDekabr ayı üçün server avadanlığına göstərilmiş texniki xidmətə görə hesab-faktura № KX-1450 əlavə olunur. "
              "Ödənişin on gün ərzində köçürülməsini xahiş edirik.\n\nMaliyyə direktoru",
         ev=["hesab-faktura № KX-1450", "Ödənişin", "köçürülməsini"],
         votes=[MU] * 5, status="routed", derk="K. Nəsirov — göstərilmiş xidmətləri İT bölməsi ilə təsdiqləyib ödənişi icra edin."),
    dict(day=0, at=170, sender="Gənclər Elmi Şurası", type="Dəvət məktubu", title="Beynəlxalq tələbə konfransına məruzəçi dəvəti",
         urg="Adi", dl=12, src="email", out="GEŞ-63",
         text="Elmi işlər üzrə prorektora\n\nAprel ayında keçiriləcək beynəlxalq tələbə elmi konfransına universitetin gənc tədqiqatçılarını "
              "məruzəçi qismində dəvət edirik. Məruzə tezislərinin qəbulu fevralın sonunadək davam edəcək.\n\nŞuranın sədri",
         ev=["beynəlxalq tələbə elmi konfransına", "gənc tədqiqatçılarını", "Məruzə tezislərinin"],
         votes=[E] * 5, status="routed", derk="T. Səfərov — dəvəti fakültələrə çatdırıb tezisləri toplayın."),
    dict(day=0, at=130, sender="Nərmin Əsgərova", type="Ərizə", title="Təqaüdün yenidən hesablanması barədə ərizə",
         urg="Orta", dl=7, src="eds", out=None,
         text="Tələbə işləri şöbəsinə\n\nMən, Hüquq fakültəsinin 3-cü kurs tələbəsi, payız semestrini əla qiymətlərlə başa vurduğum halda "
              "təqaüdüm adi məbləğdə hesablanıb. Təqaüdün yenidən hesablanmasını xahiş edirəm. Qiymət cədvəlindən çıxarış əlavə olunur.\n\nNərmin Əsgərova",
         ev=["3-cü kurs tələbəsi", "təqaüdüm adi məbləğdə hesablanıb", "yenidən hesablanmasını"],
         votes=[TI, TI, M, TI, TI], status="pending_review",
         derk="A. Həsənli — qiymət cədvəlini yoxlayıb təqaüdün yenidən hesablanması üçün təqdimat hazırlayın."),
    dict(day=0, at=95, sender="Xəzər Tədris Mərkəzi", type="Təklif məktubu", title="Birgə yay məktəbinin təşkili haqqında",
         urg="Adi", dl=23, src="email", out="XTM-88",
         text="Universitetin rektoruna\n\nMərkəzimiz gələn ilin iyul ayında universitetlə birgə yay məktəbi təşkil etməyi təklif edir. "
              "Proqrama tədqiqat seminarları və magistrantlar üçün təcrübə daxildir.\n\nHörmətlə,\nMərkəzin rəhbəri",
         ev=["birgə yay məktəbi", "tədqiqat seminarları", "magistrantlar üçün təcrübə"],
         votes=[E, E, TH, E, E], status="pending_review",
         derk="T. Səfərov — təklifi nəzərdən keçirib əməkdaşlıq imkanları barədə rəy hazırlayın."),
    dict(day=0, at=65, sender="Abşeron Enerji ASC", type="Rəsmi sorğu", title="Binaların enerji auditinin nəticələri",
         urg="Təcili", dl=2, src="scanner", out="AE-1207", file="skan_enerji_auditi.jpg",
         text="Universitetin rektoruna\n\nHörmətli rektor,\n\nŞirkətimiz tərəfindən tədris korpuslarında aparılmış enerji auditinin nəticələri əlavə olunur. "
              "İstilik sisteminin yenilənməsi və texniki xidmət üzrə tövsiyələrin icrası üçün xərc smetası da təqdim edilir. "
              "Cavabınızı yaxın günlərdə gözləyirik.\n\nƏlavə: audit hesabatı (14 vərəq), xərc smetası (3 vərəq).\n\nHörmətlə,\nBaş direktor İ. Sadıqov",
         ev=["enerji auditinin nəticələri", "İstilik sisteminin yenilənməsi", "texniki xidmət", "xərc smetası"],
         votes=[T, T, M, T, M], status="pending_review",
         derk="M. Abbaszadə — audit tövsiyələrini nəzərdən keçirib Maliyyə şöbəsi ilə birgə cavab layihəsini hazırlayın."),
    dict(day=0, at=38, sender="AzərElm İnkişaf Fondu", type="Müqavilə", title="Qrant layihəsinin maliyyələşdirilməsi müqaviləsi",
         urg="Təcili", dl=1, src="email", out="AEF-2026/417",
         text="Universitetin rektoruna\n\nHörmətli rektor,\n\nFondun 2026-cı il qrant müsabiqəsinin nəticələrinə əsasən «Xəzər sahilinin ekoloji monitorinqi» layihəsi "
              "maliyyələşdirməyə layiq görülmüşdür. Layihə üzrə ümumi büdcə 48 000 manat təşkil edir. Qrant müqaviləsinin imzalanması və "
              "smetanın təsdiqi üçün sənədlərin təqdim olunmasını xahiş edirik.\n\nƏlavə: müqavilə layihəsi (6 vərəq).\n\nHörmətlə,\nİcraçı direktor",
         ev=["maliyyələşdirməyə layiq görülmüşdür", "ümumi büdcə 48 000 manat", "smetanın təsdiqi"],
         votes=[M, M, E, M, M], status="pending_review",
         derk="S. Quliyeva — smetanı yoxlayıb müqavilə sənədlərini Fonda təqdim edin."),
    dict(day=0, at=12, sender="Rauf Məmmədov", type="Şikayət", title="Yataqxanada istilik sistemi ilə bağlı şikayət",
         urg="Təcili", dl=3, src="scanner", out=None, file="skan_yataqxana.jpg",
         text="Tələbə işləri üzrə prorektora\n\nƏrizə\n\n3 saylı yataqxanada bir həftədir istilik sistemi işləmir. Otaqlarda temperatur çox aşağıdır və "
              "tələbələr xəstələnir. Problemin təcili həll edilməsini xahiş edirəm.\n\nRauf Məmmədov, 3-cü kurs",
         ev=["yataqxanada", "istilik sistemi işləmir", "tələbələr", "təcili həll edilməsini"],
         votes=[T, TI, T, T, TI], status="pending_review",
         derk="M. Abbaszadə — 3 saylı yataqxanada istilik sistemini təcili yoxlayıb nəticə barədə məlumat verin."),
]


def _received(s: dict, now: datetime) -> datetime:
    if s["day"] == 0:
        return now - timedelta(minutes=s["at"])
    h, m = map(int, s["at"].split(":"))
    return datetime.combine(now.date() - timedelta(days=s["day"]), datetime.min.time()) + timedelta(hours=h, minutes=m)


def _copy_asset(name: str) -> str | None:
    src = ASSETS / name
    if not src.exists():
        return None
    dst = settings.upload_dir / f"seed_{name}"
    shutil.copyfile(src, dst)
    return str(dst)


def _schema_outdated() -> bool:
    existing = inspect(engine)
    tables = set(existing.get_table_names())
    return any(
        t.name in tables and not {c.name for c in t.columns} <= {c["name"] for c in existing.get_columns(t.name)}
        for t in Base.metadata.sorted_tables
    )


def taxonomy_departments() -> list[dict]:
    return yaml.safe_load(TAXONOMY.read_text(encoding="utf-8"))["departments"]


def _executor(dept: Department, derkenar: str) -> Executor:
    return next((e for e in dept.executors if e.name.split()[-1] in derkenar), dept.executors[0])


def seed(reset: bool = False) -> None:
    if reset or _schema_outdated():
        Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    db = SessionLocal()
    try:
        if db.scalar(select(Department.id).limit(1)):
            return
        by_name: dict[str, Department] = {}
        for t in taxonomy_departments():
            kw, head, color, execs = STAFF[t["code"]]
            d = Department(code=t["code"], name=t["name"], description=t["description"], keywords=kw, head=head, color=color)
            d.executors = [Executor(name=n, title=tt) for n, tt in execs]
            db.add(d)
            by_name[t["code"]] = d
        db.flush()

        now = datetime.now()
        today = date.today()
        # Oldest first, so ids and intake numbers grow with time like real intake (next upload continues the sequence).
        for i, s in enumerate(sorted(SAMPLES, key=lambda s: _received(s, now))):
            received = _received(s, now)
            path = _copy_asset(s["file"]) if s.get("file") else None
            doc = Document(
                intake_number=f"DX-{1001 + i}", source=s["src"], text=s["text"], title=s["title"], doc_type=s["type"],
                sender=s["sender"], outgoing_number=s["out"], deadline=today + timedelta(days=s["dl"]), urgency=s["urg"],
                status=s["status"], processing_step="done", is_sample=True, received_at=received,
                file_path=path, original_filename=s.get("file") if path else None,
                summary=f"{s['sender']} tərəfindən göndərilmiş {s['type'].lower()}: {s['title'][0].lower() + s['title'][1:]}.",
            )
            db.add(doc)
            db.flush()
            votes = s["votes"]
            top = max(set(votes), key=votes.count)
            dept = by_name[top]
            shares = {by_name[n].name: votes.count(n) / len(votes) for n in set(votes)}
            db.add(RoutingDecision(
                document_id=doc.id, suggested_department_id=dept.id, confidence=shares[dept.name],
                per_department_scores=shares, votes=[], source="classifier", evidence=s["ev"], derkenar_draft=s["derk"],
                model_name="nümunə (seed)", latency_ms=0, created_at=received,
            ))
            db.add(AuditEvent(document_id=doc.id, actor="Sistem", text="Nümunə sənəd (seed) əlavə edildi", time=received))
            if s["status"] == "routed":
                db.add(Assignment(document_id=doc.id, department_id=dept.id, executor_id=_executor(dept, s["derk"]).id,
                                  derkenar_text=s["derk"], decided_by="ai", decided_at=received + timedelta(minutes=1)))
                db.add(AuditEvent(document_id=doc.id, actor="AI", text=f"Avtomatik yönləndirildi: {dept.name} (nümunə)",
                                  time=received + timedelta(minutes=1)))
            elif s["status"] == "sent":
                final = by_name[s.get("final", top)]
                when = received + timedelta(minutes=25 + 7 * (i % 5))
                if final.id != dept.id:
                    db.add(Correction(document_id=doc.id, from_department_id=dept.id, to_department_id=final.id,
                                      document_text=s["text"], user="Kargüzar", created_at=when))
                    db.add(AuditEvent(document_id=doc.id, actor="Kargüzar", text=f"Şöbə dəyişdirildi: {dept.name} → {final.name}", time=when))
                exe = _executor(final, s.get("final_derk", s["derk"]))
                db.add(Assignment(document_id=doc.id, department_id=final.id, executor_id=exe.id,
                                  derkenar_text=s.get("final_derk", s["derk"]), decided_by="user", decided_at=when))
                db.add(AuditEvent(document_id=doc.id, actor="Kargüzar", text=f"Təsdiqləndi və göndərildi: {final.name}", time=when))
        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to cp1252, which has no ı/ə
    seed(reset="--reset" in sys.argv)
    print("Seed tamamlandı.")
