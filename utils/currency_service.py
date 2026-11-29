import os
import json
import urllib.request
import math
import sys
from datetime import datetime, timezone

if getattr(sys, "frozen", False):
    cache_dir = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".budgetwise")
    CACHE_FILE = os.path.join(cache_dir, "BudgetWise AI", "currency_cache.json")
else:
    CACHE_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "currency_cache.json")

WORLD_COUNTRIES = {
    "Afghanistan": ("🇦🇫", "AFN", "؋", 46.50),
    "Albania": ("🇦🇱", "ALL", "L", 60.50),
    "Algeria": ("🇩🇿", "DZD", "د.ج", 89.00),
    "Andorra": ("🇦🇩", "EUR", "€", 0.61),
    "Angola": ("🇦🇴", "AOA", "Kz", 560.00),
    "Antigua and Barbuda": ("🇦🇬", "XCD", "$", 1.78),
    "Argentina": ("🇦🇷", "ARS", "$", 620.00),
    "Armenia": ("🇦🇲", "AMD", "֏", 255.00),
    "Australia": ("🇦🇺", "AUD", "$", 1.00),
    "Austria": ("🇦🇹", "EUR", "€", 0.61),
    "Azerbaijan": ("🇦🇿", "AZN", "₼", 1.12),
    "Bahamas": ("🇧🇸", "BSD", "$", 0.66),
    "Bahrain": ("🇧🇭", "BHD", ".د.ب", 0.25),
    "Bangladesh": ("🇧🇩", "BDT", "৳", 78.50),
    "Barbados": ("🇧🇧", "BBD", "$", 1.32),
    "Belarus": ("🇧🇾", "BYN", "Br", 2.15),
    "Belgium": ("🇧🇪", "EUR", "€", 0.61),
    "Belize": ("🇧🇿", "BZD", "$", 1.32),
    "Benin": ("🇧🇯", "XOF", "CFA", 400.00),
    "Bhutan": ("🇧🇹", "BTN", "Nu.", 55.50),
    "Bolivia": ("🇧🇴", "BOB", "Bs.", 4.55),
    "Bosnia and Herzegovina": ("🇧🇦", "BAM", "KM", 1.19),
    "Botswana": ("🇧🇼", "BWP", "P", 9.00),
    "Brazil": ("🇧🇷", "BRL", "R$", 3.65),
    "Brunei": ("🇧🇳", "BND", "$", 0.89),
    "Bulgaria": ("🇧🇬", "BGN", "лв", 1.19),
    "Burkina Faso": ("🇧🇫", "XOF", "CFA", 400.00),
    "Burundi": ("🇧🇮", "BIF", "FBu", 1900.00),
    "Cabo Verde": ("🇨🇻", "CVE", "$", 67.00),
    "Cambodia": ("🇰🇭", "KHR", "៛", 2700.00),
    "Cameroon": ("🇨🇲", "XAF", "FCFA", 400.00),
    "Canada": ("🇨🇦", "CAD", "$", 0.90),
    "Central African Republic": ("🇨🇫", "XAF", "FCFA", 400.00),
    "Chad": ("🇹🇩", "XAF", "FCFA", 400.00),
    "Chile": ("🇨🇱", "CLP", "$", 620.00),
    "China": ("🇨🇳", "CNY", "¥", 4.75),
    "Colombia": ("🇨🇴", "COP", "$", 2680.00),
    "Comoros": ("🇰🇲", "KMF", "CF", 300.00),
    "Congo (DRC)": ("🇨🇩", "CDF", "FC", 1850.00),
    "Congo (Republic)": ("🇨🇬", "XAF", "FCFA", 400.00),
    "Costa Rica": ("🇨🇷", "CRC", "₡", 340.00),
    "Croatia": ("🇭🇷", "EUR", "€", 0.61),
    "Cuba": ("🇨🇺", "CUP", "$", 15.80),
    "Cyprus": ("🇨🇾", "EUR", "€", 0.61),
    "Czech Republic": ("🇨🇿", "CZK", "Kč", 15.20),
    "Denmark": ("🇩🇰", "DKK", "kr", 4.55),
    "Djibouti": ("🇩🇯", "DJF", "Fdj", 117.00),
    "Dominica": ("🇩🇲", "XCD", "$", 1.78),
    "Dominican Republic": ("🇩🇴", "DOP", "RD$", 39.00),
    "Ecuador": ("🇪🇨", "USD", "$", 0.66),
    "Egypt": ("🇪🇬", "EGP", "E£", 32.00),
    "El Salvador": ("🇸🇻", "USD", "$", 0.66),
    "Equatorial Guinea": ("🇬🇶", "XAF", "FCFA", 400.00),
    "Eritrea": ("🇪🇷", "ERN", "Nfk", 9.90),
    "Estonia": ("🇪🇪", "EUR", "€", 0.61),
    "Eswatini": ("🇸🇿", "SZL", "E", 12.10),
    "Ethiopia": ("🇪🇹", "ETB", "Br", 78.00),
    "Fiji": ("🇫🇯", "FJD", "$", 1.48),
    "Finland": ("🇫🇮", "EUR", "€", 0.61),
    "France": ("🇫🇷", "EUR", "€", 0.61),
    "Gabon": ("🇬🇦", "XAF", "FCFA", 400.00),
    "Gambia": ("🇬🇲", "GMD", "D", 45.00),
    "Georgia": ("🇬🇪", "GEL", "₾", 1.78),
    "Germany": ("🇩🇪", "EUR", "€", 0.61),
    "Ghana": ("🇬🇭", "GHS", "₵", 10.20),
    "Greece": ("🇬🇷", "EUR", "€", 0.61),
    "Grenada": ("🇬🇩", "XCD", "$", 1.78),
    "Guatemala": ("🇬🇹", "GTQ", "Q", 5.10),
    "Guinea": ("🇬🇳", "GNF", "FG", 5650.00),
    "Guinea-Bissau": ("🇬🇼", "XOF", "CFA", 400.00),
    "Guyana": ("🇬🇾", "GYD", "$", 138.00),
    "Haiti": ("🇭🇹", "HTG", "G", 87.00),
    "Honduras": ("🇭🇳", "HNL", "L", 16.30),
    "Hong Kong": ("🇭🇰", "HKD", "$", 5.15),
    "Hungary": ("🇭🇺", "HUF", "Ft", 240.00),
    "Iceland": ("🇮🇸", "ISK", "kr", 91.00),
    "India": ("🇮🇳", "INR", "₹", 55.50),
    "Indonesia": ("🇮🇩", "IDR", "Rp", 10750.00),
    "Iran": ("🇮🇷", "IRR", "﷼", 27800.00),
    "Iraq": ("🇮🇶", "IQD", "ع.د", 865.00),
    "Ireland": ("🇮🇪", "EUR", "€", 0.61),
    "Israel": ("🇮🇱", "ILS", "₪", 2.45),
    "Italy": ("🇮🇹", "EUR", "€", 0.61),
    "Ivory Coast": ("🇨🇮", "XOF", "CFA", 400.00),
    "Jamaica": ("🇯🇲", "JMD", "J$", 103.00),
    "Japan": ("🇯🇵", "JPY", "¥", 102.50),
    "Jordan": ("🇯🇴", "JOD", "JD", 0.47),
    "Kazakhstan": ("🇰🇿", "KZT", "₸", 310.00),
    "Kenya": ("🇰🇪", "KES", "KSh", 85.00),
    "Kiribati": ("🇰🇮", "AUD", "$", 1.00),
    "Kuwait": ("🇰🇼", "KWD", "KD", 0.20),
    "Kyrgyzstan": ("🇰🇬", "KGS", "с", 57.00),
    "Laos": ("🇱🇦", "LAK", "₭", 14500.00),
    "Latvia": ("🇱🇻", "EUR", "€", 0.61),
    "Lebanon": ("🇱🇧", "LBP", "L£", 59000.00),
    "Lesotho": ("🇱🇸", "LSL", "L", 12.10),
    "Liberia": ("🇱🇷", "LRD", "$", 128.00),
    "Libya": ("🇱🇾", "LYD", "LD", 3.20),
    "Liechtenstein": ("🇱🇮", "CHF", "CHF", 0.58),
    "Lithuania": ("🇱🇹", "EUR", "€", 0.61),
    "Luxembourg": ("🇱🇺", "EUR", "€", 0.61),
    "Madagascar": ("🇲🇬", "MGA", "Ar", 3000.00),
    "Malawi": ("🇲🇼", "MWK", "MK", 1150.00),
    "Malaysia": ("🇲🇾", "MYR", "RM", 3.10),
    "Maldives": ("🇲🇻", "MVR", "Rf", 10.20),
    "Mali": ("🇲🇱", "XOF", "CFA", 400.00),
    "Malta": ("🇲🇹", "EUR", "€", 0.61),
    "Marshall Islands": ("🇲🇭", "USD", "$", 0.66),
    "Mauritania": ("🇲🇷", "MRU", "UM", 26.20),
    "Mauritius": ("🇲🇺", "MUR", "₨", 30.50),
    "Mexico": ("🇲🇽", "MXN", "$", 11.90),
    "Micronesia": ("🇫🇲", "USD", "$", 0.66),
    "Moldova": ("🇲🇩", "MDL", "L", 11.70),
    "Monaco": ("🇲🇨", "EUR", "€", 0.61),
    "Mongolia": ("🇲🇳", "MNT", "₮", 2250.00),
    "Montenegro": ("🇲🇪", "EUR", "€", 0.61),
    "Morocco": ("🇲🇦", "MAD", "DH", 6.55),
    "Mozambique": ("🇲🇿", "MZN", "MT", 42.00),
    "Myanmar": ("🇲🇲", "MMK", "K", 1380.00),
    "Namibia": ("🇳🇦", "NAD", "$", 12.10),
    "Nauru": ("🇳🇷", "AUD", "$", 1.00),
    "Nepal": ("🇳🇵", "NPR", "रू", 88.80),
    "Netherlands": ("🇳🇱", "EUR", "€", 0.61),
    "New Zealand": ("🇳🇿", "NZD", "$", 1.10),
    "Nicaragua": ("🇳🇮", "NIO", "C$", 24.30),
    "Niger": ("🇳🇪", "XOF", "CFA", 400.00),
    "Nigeria": ("🇳🇬", "NGN", "₦", 1050.00),
    "North Korea": ("🇰🇵", "KPW", "₩", 594.00),
    "North Macedonia": ("🇲🇰", "MKD", "ден", 37.50),
    "Norway": ("🇳🇴", "NOK", "kr", 7.10),
    "Oman": ("🇴🇲", "OMR", "RO", 0.25),
    "Pakistan": ("🇵🇰", "PKR", "₨", 184.00),
    "Palau": ("🇵🇼", "USD", "$", 0.66),
    "Palestine": ("🇵🇸", "ILS", "₪", 2.45),
    "Panama": ("🇵🇦", "PAB", "B/.", 0.66),
    "Papua New Guinea": ("🇵🇬", "PGK", "K", 2.60),
    "Paraguay": ("🇵🇾", "PYG", "₲", 5100.00),
    "Peru": ("🇵🇪", "PEN", "S/.", 2.48),
    "Philippines": ("🇵🇭", "PHP", "₱", 38.20),
    "Poland": ("🇵🇱", "PLN", "zł", 2.62),
    "Portugal": ("🇵🇹", "EUR", "€", 0.61),
    "Qatar": ("🇶🇦", "QAR", "QR", 2.40),
    "Romania": ("🇷🇴", "RON", "lei", 3.03),
    "Russia": ("🇷🇺", "RUB", "₽", 60.00),
    "Rwanda": ("🇷🇼", "RWF", "FRw", 890.00),
    "Saint Kitts and Nevis": ("🇰🇳", "XCD", "$", 1.78),
    "Saint Lucia": ("🇱🇨", "XCD", "$", 1.78),
    "Saint Vincent": ("🇻🇨", "XCD", "$", 1.78),
    "Samoa": ("🇼🇸", "WST", "WS$", 1.82),
    "San Marino": ("🇸🇲", "EUR", "€", 0.61),
    "Sao Tome and Principe": ("🇸🇹", "STN", "Db", 15.00),
    "Saudi Arabia": ("🇸🇦", "SAR", "﷼", 2.48),
    "Senegal": ("🇸🇳", "XOF", "CFA", 400.00),
    "Serbia": ("🇷🇸", "RSD", "дин.", 71.50),
    "Seychelles": ("🇸🇨", "SCR", "SR", 9.20),
    "Sierra Leone": ("🇸🇱", "SLE", "Le", 15.00),
    "Singapore": ("🇸🇬", "SGD", "$", 0.89),
    "Slovakia": ("🇸🇰", "EUR", "€", 0.61),
    "Slovenia": ("🇸🇮", "EUR", "€", 0.61),
    "Solomon Islands": ("🇸🇧", "SBD", "$", 5.60),
    "Somalia": ("🇸🇴", "SOS", "Sh", 376.00),
    "South Africa": ("🇿🇦", "ZAR", "R", 12.10),
    "South Korea": ("🇰🇷", "KRW", "₩", 910.00),
    "South Sudan": ("🇸🇸", "SSP", "£", 860.00),
    "Spain": ("🇪🇸", "EUR", "€", 0.61),
    "Sri Lanka": ("🇱🇰", "LKR", "Rs", 201.00),
    "Sudan": ("🇸🇩", "SDG", "SDG", 400.00),
    "Suriname": ("🇸🇷", "SRD", "$", 23.00),
    "Sweden": ("🇸🇪", "SEK", "kr", 7.00),
    "Switzerland": ("🇨🇭", "CHF", "CHF", 0.58),
    "Syria": ("🇸🇾", "SYP", "LS", 8580.00),
    "Taiwan": ("🇹🇼", "TWD", "NT$", 21.30),
    "Tajikistan": ("🇹🇯", "TJS", "SM", 7.20),
    "Tanzania": ("🇹🇿", "TZS", "TSh", 1750.00),
    "Thailand": ("🇹🇭", "THB", "฿", 24.20),
    "Timor-Leste": ("🇹🇱", "USD", "$", 0.66),
    "Togo": ("🇹🇬", "XOF", "CFA", 400.00),
    "Tonga": ("🇹🇴", "TOP", "T$", 1.55),
    "Trinidad and Tobago": ("🇹🇹", "TTD", "TT$", 4.47),
    "Tunisia": ("🇹🇳", "TND", "DT", 2.05),
    "Turkey": ("🇹🇷", "TRY", "₺", 22.40),
    "Turkmenistan": ("🇹🇲", "TMT", "T", 2.31),
    "Tuvalu": ("🇹🇻", "AUD", "$", 1.00),
    "Uganda": ("🇺🇬", "UGX", "USh", 2450.00),
    "Ukraine": ("🇺🇦", "UAH", "₴", 27.20),
    "United Arab Emirates": ("🇦🇪", "AED", "د.إ", 2.42),
    "United Kingdom": ("🇬🇧", "GBP", "£", 0.52),
    "United States": ("🇺🇸", "USD", "$", 0.66),
    "Uruguay": ("🇺🇾", "UYU", "$U", 26.50),
    "Uzbekistan": ("🇺🇿", "UZS", "so'm", 8300.00),
    "Vanuatu": ("🇻🇺", "VUV", "VT", 79.00),
    "Vatican City": ("🇻🇦", "EUR", "€", 0.61),
    "Venezuela": ("🇻🇪", "VES", "Bs.S", 24.10),
    "Vietnam": ("🇻🇳", "VND", "₫", 16500.00),
    "Yemen": ("🇾🇪", "YER", "﷼", 165.00),
    "Zambia": ("🇿🇲", "ZMW", "ZK", 17.50),
    "Zimbabwe": ("🇿🇼", "ZWG", "$", 9.20)
}

def load_country_currency_data():
    live_rates = {}
    rate_timestamp = None
    loaded_from_cache = False
    try:
        req = urllib.request.Request(
            "https://open.er-api.com/v6/latest/AUD",
            headers={"User-Agent": "BudgetWiseAI-App"}
        )
        # Keep app startup responsive when offline; cached or bundled values are immediate.
        with urllib.request.urlopen(req, timeout=1) as resp:
            data = json.loads(resp.read().decode('utf-8'))
            if data.get("result") == "success" and isinstance(data.get("rates"), dict):
                live_rates = data["rates"]
                rate_timestamp = data.get("time_last_update_utc") or datetime.now(timezone.utc).isoformat()
                os.makedirs(os.path.dirname(CACHE_FILE), exist_ok=True)
                with open(CACHE_FILE, "w", encoding="utf-8") as f:
                    json.dump({"rates": live_rates, "updated_at": rate_timestamp}, f)
    except Exception:
        if os.path.exists(CACHE_FILE):
            try:
                with open(CACHE_FILE, "r", encoding="utf-8") as f:
                    cached = json.load(f)
                if isinstance(cached, dict) and isinstance(cached.get("rates"), dict):
                    live_rates = cached["rates"]
                    rate_timestamp = cached.get("updated_at")
                    loaded_from_cache = True
                elif isinstance(cached, dict):
                    # Backward compatibility with the former rates-only cache.
                    live_rates = cached
                    rate_timestamp = datetime.fromtimestamp(os.path.getmtime(CACHE_FILE), timezone.utc).isoformat()
                    loaded_from_cache = True
            except Exception:
                live_rates = {}

    country_dict = {}
    for country, (flag, code, symbol, fallback_rate) in WORLD_COUNTRIES.items():
        key_name = f"{country} {flag}"
        candidate_rate = live_rates.get(code)
        is_live_rate = candidate_rate is not None
        try:
            rate = float(candidate_rate) if is_live_rate else float(fallback_rate)
            if not math.isfinite(rate) or rate <= 0:
                raise ValueError
        except (TypeError, ValueError):
            rate = float(fallback_rate)
            is_live_rate = False
        country_dict[key_name] = {
            "currency": f"{code} ({symbol})",
            "rate": rate,
            "rate_source": (
                "Cached exchange-rate feed" if is_live_rate and loaded_from_cache
                else "Live exchange-rate feed" if is_live_rate
                else "Bundled reference rate"
            ),
            "rate_updated_at": rate_timestamp if is_live_rate else None,
        }

    return country_dict
