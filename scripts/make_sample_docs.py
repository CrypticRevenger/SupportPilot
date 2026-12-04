"""Generate fictional sample PDFs for the demo knowledge base (Brightleaf is not a real company)."""
from pathlib import Path

from fpdf import FPDF

OUT = Path(__file__).resolve().parent.parent / "sample_docs"

DOCS = {
    "Brightleaf_Support_Handbook.pdf": [
        ("Brightleaf Home Appliances - Customer Support Handbook", [
            "Fictional sample document for the SupportPilot demo.",
        ]),
        ("1. Returns and Refunds", [
            "Customers may return any unused product within 30 days of delivery for a full refund. Items must be in "
            "original packaging with all accessories and the invoice.",
            "Damaged or defective items can be returned within 60 days of delivery. Brightleaf pays return shipping for "
            "damaged items and issues a refund or replacement within 5 business days of receiving the item.",
            "Refunds go to the original payment method within 7 business days. Customers can choose store credit instead, "
            "which includes a 10% bonus.",
            "Installed air conditioners can only be returned if a Brightleaf technician confirms a manufacturing defect.",
        ]),
        ("2. Warranty", [
            "Large appliances (refrigerators, washing machines, air conditioners) carry a 2-year comprehensive warranty. "
            "Compressors and motors are covered for 5 years.",
            "Small appliances (mixers, kettles, irons, toasters) carry a 1-year warranty.",
            "The warranty does not cover physical damage, water damage, power-surge damage without a stabiliser, or repairs "
            "by unauthorised technicians.",
            "To activate the 5-year motor and compressor warranty, the product must be registered within 15 days of purchase "
            "at brightleaf.example/register or through the assistant.",
        ]),
        ("3. Shipping, Delivery and Installation", [
            "Standard delivery takes 3-5 business days in metro cities and 5-8 business days elsewhere. Delivery is free on "
            "orders above Rs 999.",
            "Express next-business-day delivery is available in 12 metro cities for Rs 299.",
            "Large appliances include free installation within 48 hours of delivery. Wall-mounting brackets for ACs cost Rs 650.",
        ]),
        ("4. Service, Escalation and Safety", [
            "Service requests are answered within 24 hours. If an issue is not resolved within 72 hours, escalate to the "
            "Tier 2 team and share the new ticket number with the customer.",
            "Safety complaints (sparks, smoke, burning smell, gas smell, electric shock) are always urgent. The customer must "
            "switch off and unplug the appliance immediately and a technician visit is scheduled within 4 hours.",
            "Support hours: 8 am to 10 pm, all days. Phone support: 1800-000-0000 (toll free, fictional).",
        ]),
    ],
    "Brightleaf_Product_Catalog_2026.pdf": [
        ("Brightleaf Product Catalog 2026", ["Fictional sample document for the SupportPilot demo. Prices include GST."]),
        ("Refrigerators", [
            "FrostFree 340L Refrigerator: 3-star energy rating, inverter compressor, convertible freezer, price Rs 32,990.",
            "FrostFree 260L Refrigerator: 3-star energy rating, inverter compressor, price Rs 24,490.",
            "DuoCool 580L Side-by-Side: 5-star rating, water dispenser, Wi-Fi app control, price Rs 74,990.",
        ]),
        ("Washing Machines", [
            "AquaWave 8kg Front Load: 5-star rating, steam wash removes 99.9% allergens, 1400 RPM, price Rs 36,490.",
            "AquaWave 7kg Top Load: 5-star rating, quick 15-minute wash, price Rs 19,990.",
        ]),
        ("Air Conditioners", [
            "CoolBreeze 1.5 Ton Split AC: 5-star rating, Wi-Fi control, copper condenser, cools rooms up to 180 sq ft, "
            "price Rs 41,990.",
            "CoolBreeze 1 Ton Split AC: 3-star rating, for rooms up to 110 sq ft, price Rs 31,490.",
        ]),
        ("Small Appliances", [
            "BrewMate Electric Kettle 1.7L: auto shut-off, price Rs 1,499. MixPro 750W Mixer Grinder: 3 jars, price Rs 3,299.",
        ]),
    ],
    "Brightleaf_Business_Sales.pdf": [
        ("Brightleaf for Business - Bulk and Corporate Orders", ["Fictional sample document for the SupportPilot demo."]),
        ("Who it is for", [
            "Hotels, hostels, offices, hospitals, builders and resellers buying 10 or more units.",
        ]),
        ("Pricing and terms", [
            "Bulk orders of 10-49 units get 8% off list price; 50 or more units get 12% off plus a dedicated account manager.",
            "Business customers receive GST invoices, extended 3-year warranty on all large appliances, and priority service "
            "with a 12-hour response time.",
            "Quotes are prepared by the sales team within one business day. To request a quote, share your name, email, "
            "phone number, product and quantity.",
        ]),
    ],
}


def build(name: str, sections) -> None:
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    for i, (heading, paras) in enumerate(sections):
        if i == 3:
            pdf.add_page()
        pdf.set_font("Helvetica", "B", 16 if i == 0 else 13)
        pdf.multi_cell(0, 8, heading)
        pdf.ln(2)
        pdf.set_font("Helvetica", size=11)
        for p in paras:
            pdf.multi_cell(0, 6, p)
            pdf.ln(2)
        pdf.ln(3)
    OUT.mkdir(exist_ok=True)
    pdf.output(str(OUT / name))


if __name__ == "__main__":
    for n, s in DOCS.items():
        build(n, s)
        print("wrote", OUT / n)
