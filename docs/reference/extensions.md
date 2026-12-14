# Extensions

Lamb provides optional extensions for additional functionality.

## GeoIP

GeoIP2 integration for geolocation lookups.

**Configuration:**
```python
# settings.py
LAMB_GEOIP2_DB_CITY = "/var/lib/GeoIP/GeoLite2-City.mmdb"
LAMB_GEOIP2_DB_COUNTRY = "/var/lib/GeoIP/GeoLite2-Country.mmdb"
LAMB_GEOIP2_DB_ASN = "/var/lib/GeoIP/GeoLite2-ASN.mmdb"
```

**Usage:**
```python
from lamb.ext.geoip import get_geo_info

geo = get_geo_info("8.8.8.8")
print(geo.city, geo.country, geo.asn)
```

**Features:**
- City, country, ASN lookups
- IPv4 and IPv6 support
- Caching for performance

---

## lxml

lxml integration for XML processing.

**Usage:**
```python
from lamb.ext.lxml import parse_xml

xml_data = b"<root><item>value</item></root>"
tree = parse_xml(xml_data)
```

**Features:**
- Fast XML parsing
- XPath support
- Schema validation

---

## Settings Reference

| Setting | Purpose | Default |
|---------|---------|---------|
| `LAMB_GEOIP2_DB_CITY` | Path to GeoIP2 city database | `None` |
| `LAMB_GEOIP2_DB_COUNTRY` | Path to GeoIP2 country database | `None` |
| `LAMB_GEOIP2_DB_ASN` | Path to GeoIP2 ASN database | `None` |

---

## Installation

Extensions are optional. Install dependencies as needed:

```bash
# GeoIP2
pip install geoip2

# lxml
pip install lxml
```

---

## See Also

- [Device Info](../reference/glossary.md#device-info)
- [Middleware](../core/middleware.md#lambdeviceinfomiddleware)
