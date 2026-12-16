from __future__ import annotations

from typing import Any
import pandas as pd
from app.services.crime_heads import load_official_crime_heads


RECOMMENDATION_PLAYBOOK: dict[str, dict[str, Any]] = {
    "computer related offences": {
        "priority": "Critical",
        "actions": [
            "Enforce endpoint detection & response (EDR), least-privilege IAM, and phishing-resistant MFA.",
            "Harden exposed web apps, APIs, and remote access ports with WAF rules and continuous vulnerability patching.",
            "Enable centralized SIEM logging and rapid CERT-In incident escalation workflows.",
        ],
    },
    "fraud": {
        "priority": "Critical",
        "actions": [
            "Deploy real-time transaction velocity checks and behavioral fraud scoring across banking and UPI rails.",
            "Promote immediate 1930 Cyber Helpline and cybercrime.gov.in reporting within the golden hour to freeze mule accounts.",
            "Mandate out-of-band alerts for beneficiary additions, SIM swaps, and high-value transfers.",
        ],
    },
    "cheating": {
        "priority": "High",
        "actions": [
            "Educate citizens against unsolicited KYC updates, fake customer-care numbers, and remote-screen-sharing apps.",
            "Verify merchant/loan/investment apps against RBI and SEBI whitelists before transacting.",
            "Coordinate bank-to-LEA lien marking (CFCFRMS) to recover cheated funds quickly.",
        ],
    },
    "publication/transmission of obscene / sexually explicit act in electronic form": {
        "priority": "High",
        "actions": [
            "Provide rapid takedown escalation with social platforms and NCII/StopNCII hash-matching tools.",
            "Establish victim-centric cyber-cell support and preserve URLs, headers, and metadata for prosecution.",
            "Run school/college digital safety programs covering consent, privacy locks, and anonymous reporting.",
        ],
    },
    "cyber stalking/bullying of women/children": {
        "priority": "High",
        "actions": [
            "Tighten social profile privacy, disable public location metadata, and enable strict friend/DM filters.",
            "Preserve screenshots, profile IDs, and message headers for immediate filing on cybercrime.gov.in (Women & Children wing).",
            "Deploy rapid platform reporting and local cyber-cell protection orders for repeat harassment.",
        ],
    },
    "cyber blackmailing/threatening": {
        "priority": "High",
        "actions": [
            "Advise victims never to pay extortion demands and immediately preserve chat/call logs and payment handles.",
            "Block offender handles, lock social accounts, and report extortion/sextortion via 1930 or cybercrime.gov.in.",
            "Trace mule UPI IDs and VoIP/SIM registrations through coordinated LEA telecom requests.",
        ],
    },
    "forgery": {
        "priority": "High",
        "actions": [
            "Adopt cryptographic digital signatures and QR-verifiable e-documents for official certificates and invoices.",
            "Verify sender domains with DMARC/DKIM and cross-check payment-instruction changes via trusted callbacks.",
            "Audit document intake pipelines for tampered PDFs, metadata anomalies, and cloned letterheads.",
        ],
    },
    "fake news on social media": {
        "priority": "Medium",
        "actions": [
            "Partner with fact-checking units to issue rapid official clarifications during viral misinformation spikes.",
            "Flag coordinated bot networks and impersonation handles to platform trust-and-safety teams.",
            "Promote media literacy on verifying official government and news handles before forwarding.",
        ],
    },
    "fake profile": {
        "priority": "Medium",
        "actions": [
            "Use platform impersonation takedown forms with verified ID and monitor brand/executive lookalike handles.",
            "Enable hardware/app 2FA and account-recovery locks across all social media profiles.",
            "Alert contacts immediately if a cloned profile solicits urgent money transfers.",
        ],
    },
    "data theft": {
        "priority": "Critical",
        "actions": [
            "Enforce data-loss prevention (DLP), USB/exfiltration controls, and field-level encryption for PII.",
            "Audit third-party vendor access, rotate API keys, and enforce zero-trust network segmentation.",
            "Monitor dark-web credential/database dumps and trigger mandatory breach notifications.",
        ],
    },
    "tampering computer source documents": {
        "priority": "High",
        "actions": [
            "Require signed commits, protected branches, and immutable audit trails for code and configuration repos.",
            "Monitor file-integrity (FIM) on production servers, databases, and financial ledgers.",
            "Separate developer, staging, and production credentials with strict role-based approval.",
        ],
    },
    "cyber terrorism": {
        "priority": "Critical",
        "actions": [
            "Air-gap or strictly segment critical infrastructure (OT/ICS) from corporate IT networks.",
            "Maintain 24/7 SOC threat hunting, DDoS mitigation, and NCIIPC/CERT-In coordinated incident drills.",
            "Enforce hardware MFA and zero-trust access for all privileged infrastructure operators.",
        ],
    },
    "organized cyber crimes": {
        "priority": "Critical",
        "actions": [
            "Share IOCs, mule-account clusters, and SIM-box intelligence across state cyber-cells via I4C.",
            "Enforce strict telecom KYC checks and automated blocking of bulk international spoofed VoIP calls.",
            "Run joint financial-trail investigations targeting mule networks and crypto off-ramps.",
        ],
    },
    "breach of confidentiality & privacy": {
        "priority": "High",
        "actions": [
            "Apply strict data-minimization, role-based access controls, and masking for Aadhaar/PAN/health records.",
            "Encrypt stored and transmitted personal data and log every sensitive record access.",
            "Conduct periodic privacy impact assessments and staff confidentiality training.",
        ],
    },
    "unauthorized access/attempt to access protected computer system": {
        "priority": "Critical",
        "actions": [
            "Lock down administrative interfaces behind VPN/ZTNA with phishing-resistant MFA.",
            "Deploy automated brute-force lockouts, anomaly alerts on off-hours logins, and EDR isolation.",
            "Patch internet-facing services and audit firewall/SSH rules continuously.",
        ],
    },
    "interception or monitoring or decryption of information": {
        "priority": "High",
        "actions": [
            "Mandate TLS 1.3 with HSTS and certificate pinning for sensitive applications.",
            "Use end-to-end encrypted communication channels and secure DNS (DoH/DoT).",
            "Scan corporate networks for rogue access points, MITM proxies, and unauthorized packet sniffers.",
        ],
    },
    "publication of electronic signatures for fraudulent purposes": {
        "priority": "High",
        "actions": [
            "Store Digital Signature Certificate (DSC) private keys on FIPS-compliant hardware tokens with PIN protection.",
            "Monitor Certificate Authority issuance logs and revoke compromised certificates immediately.",
            "Validate signature timestamps and revocation status (CRL/OCSP) on all signed filings.",
        ],
    },
    "abetment of suicide (online)": {
        "priority": "Critical",
        "actions": [
            "Deploy crisis-helpline escalation and rapid platform takedown for self-harm/coercion groups.",
            "Coordinate cyber-cells with mental health services and schools for early warning outreach.",
            "Preserve digital coercion evidence immediately for urgent law-enforcement intervention.",
        ],
    },
    "sexual intercourse by deceitful means": {
        "priority": "High",
        "actions": [
            "Educate users on verifying online identities before sharing personal data or meeting offline.",
            "Provide confidential legal and cyber-forensic support for preserving chat/dating-app evidence.",
            "Coordinate with platforms to suspend repeat fraudulent profiles.",
        ],
    },
    "publishing false or misleading information jeopardizing sovereignty, unity, integrity or security of india": {
        "priority": "Critical",
        "actions": [
            "Monitor coordinated disinformation campaigns targeting critical events and issue verified advisories.",
            "Coordinate platform takedown notices under IT Rules and trace origin accounts/infrastructure.",
            "Strengthen public cyber-hygiene against state-sponsored or malicious narrative manipulation.",
        ],
    },
    "defamation/morphing": {
        "priority": "Medium",
        "actions": [
            "Use watermarking/content provenance and submit expedited deepfake/morphing takedowns to platforms.",
            "Preserve original media hashes and offending URLs before reporting to cyber-cells.",
            "Enforce strict privacy settings on public photos and family albums.",
        ],
    },
    "counterfeiting": {
        "priority": "Medium",
        "actions": [
            "Use tamper-evident QR/serial verification for official documents, currency notices, and brand goods.",
            "Report counterfeit e-commerce listings and spoofed brand domains for rapid delisting.",
            "Verify payment portals and merchant SSL identities before checkout.",
        ],
    },
    "gambling act (online gambling)": {
        "priority": "Medium",
        "actions": [
            "Block illegal offshore betting apps/domains via ISP/app-store takedowns and payment-gateway filters.",
            "Raise awareness of rigged betting algorithms and predatory loan-app traps linked to online gambling.",
            "Flag mule UPI/bank handles used by illegal betting syndicates to FIU/I4C.",
        ],
    },
    "lotteries act (online lotteries)": {
        "priority": "Medium",
        "actions": [
            "Warn citizens against 'prize-winner' SMS/WhatsApp messages demanding processing fees or tax deposits.",
            "Report spoofed lottery websites and fraudulent payment links to cybercrime.gov.in.",
            "Block bulk promotional scam SMS headers via TRAI DLT enforcement.",
        ],
    },
    "copyright act": {
        "priority": "Medium",
        "actions": [
            "Issue DMCA/Copyright takedowns against piracy portals and pirated software distributions.",
            "Warn users that cracked software/media sites frequently bundle infostealers and ransomware.",
            "Monitor domain lookalikes and unauthorized content-scraping APIs.",
        ],
    },
    "trade marks act": {
        "priority": "Medium",
        "actions": [
            "Monitor typosquatted domains and counterfeit brand storefronts across marketplaces.",
            "Enforce brand-protection takedowns and domain-dispute filings for deceptive lookalikes.",
            "Publish official verified store links so customers avoid spoofed brand pages.",
        ],
    },
    "other sections of it act": {
        "priority": "Medium",
        "actions": [
            "Conduct periodic IT Act compliance audits, log retention checks, and access governance reviews.",
            "Train staff and citizens on statutory cyber reporting duties and evidence preservation.",
            "Strengthen endpoint patching and baseline network segmentation.",
        ],
    },
    "other offences": {
        "priority": "Medium",
        "actions": [
            "Maintain general cyber-hygiene: strong MFA, timely OS/app updates, and verified communication channels.",
            "Preserve digital evidence (screenshots, transaction IDs, headers) and report promptly via 1930 / cybercrime.gov.in.",
            "Review emerging local complaint patterns quarterly to refine awareness campaigns.",
        ],
    },
    "other sll crimes": {
        "priority": "Medium",
        "actions": [
            "Coordinate specialized enforcement units for sector-specific statutory cyber violations.",
            "Audit compliance with telecom, financial, and data-protection regulations.",
            "Maintain rapid evidence-preservation SOPs for online statutory offences.",
        ],
    },
    "abetment to commit offences": {
        "priority": "Medium",
        "actions": [
            "Monitor and disrupt online forums/channels soliciting cybercrime tools, mule accounts, or leaked data.",
            "Preserve chat logs and payment trails linking facilitators to primary offenders.",
            "Educate youth and gig workers against 'easy money' mule-account or SIM-selling schemes.",
        ],
    },
    "attempt to commit offences": {
        "priority": "Medium",
        "actions": [
            "Log and investigate failed intrusion attempts, credential-stuffing spikes, and port scans.",
            "Block malicious IPs/ASNs proactively and tighten MFA/CAPTCHA defenses.",
            "Share attempted attack indicators with sector CERTs to prevent follow-on breaches.",
        ],
    },
    # Legacy/custom-dataset playbooks preserved for uploaded multi-category datasets
    "phishing": {
        "priority": "High",
        "actions": [
            "Enforce DMARC, SPF, and DKIM email authentication across institutional domains.",
            "Deploy phishing-resistant MFA (FIDO2/WebAuthn) for all critical accounts.",
            "Run simulated phishing awareness campaigns and rapid URL-reporting workflows.",
        ],
    },
    "upi fraud": {
        "priority": "Critical",
        "actions": [
            "Educate users never to enter UPI PIN to receive money or scan unknown QR codes.",
            "Enable real-time transaction velocity limits and merchant verification alerts.",
            "Promote immediate reporting via 1930 helpline and cybercrime.gov.in within the golden hour.",
        ],
    },
    "online financial fraud": {
        "priority": "Critical",
        "actions": [
            "Implement behavioral fraud scoring and step-up authentication for high-value transfers.",
            "Integrate bank-to-LEA rapid fund-freeze APIs for disputed transactions.",
            "Mandate SMS/app push notifications for all debit and beneficiary-addition events.",
        ],
    },
    "identity theft": {
        "priority": "High",
        "actions": [
            "Minimize storage of Aadhaar/PAN/SSN copies and enforce field-level encryption.",
            "Enable biometric lock and credit-bureau freeze alerts for citizens.",
            "Audit OAuth/SSO token lifetimes and anomalous login geolocations.",
        ],
    },
    "ransomware": {
        "priority": "Critical",
        "actions": [
            "Maintain immutable, offline (air-gapped) 3-2-1 backups and test restoration regularly.",
            "Segment networks and restrict RDP/SMB exposure behind VPNs with MFA.",
            "Deploy EDR with automated host isolation on suspicious encryption behavior.",
        ],
    },
}


def _lookup_playbook(category_name: str) -> dict[str, Any]:
    return RECOMMENDATION_PLAYBOOK.get(
        category_name.strip().lower(),
        {
            "priority": "Medium",
            "actions": [
                f"Increase monitoring and incident response readiness for {category_name}.",
                "Preserve digital evidence and encourage immediate reporting via 1930 / cybercrime.gov.in.",
                "Conduct targeted user awareness and technical control audits.",
            ],
        },
    )


def get_recommendations(
    df: pd.DataFrame,
    state: str | None = None,
    category: str | None = None,
) -> dict[str, Any]:
    scoped = df.copy()
    if state and not scoped.empty:
        scoped = scoped[scoped["state"].str.lower() == state.lower()]

    official_heads = load_official_crime_heads()
    official_totals = {item["category"].lower(): item["total_cases"] for item in official_heads}

    # If a specific crime-head category is requested
    if category and category.lower() not in {"all", "all cybercrimes (ncrb)"}:
        cat_scoped = (
            scoped[scoped["category"].str.lower() == category.lower()]
            if not scoped.empty
            else scoped
        )
        cases = (
            int(cat_scoped["cases_count"].sum())
            if not cat_scoped.empty
            else int(official_totals.get(category.lower(), 0))
        )
        playbook = _lookup_playbook(category)
        return {
            "scope": {"state": state or "All", "category": category},
            "recommendations": [
                {
                    "category": category,
                    "total_cases": cases,
                    "priority": playbook["priority"],
                    "actions": playbook["actions"],
                }
            ],
        }

    # When dataset only has state-level totals ("All Cybercrimes (NCRB)"), pair state summary
    # with the top official national NCRB crime-head playbooks
    only_ncrb_aggregate = (
        not scoped.empty
        and (scoped["category"] == "All Cybercrimes (NCRB)").all()
    )
    if scoped.empty or only_ncrb_aggregate:
        recs: list[dict[str, Any]] = []
        if only_ncrb_aggregate and state:
            state_total = int(scoped["cases_count"].sum())
            recs.append(
                {
                    "category": f"{state} · Overall NCRB Cybercrime Response",
                    "total_cases": state_total,
                    "priority": "High",
                    "actions": [
                        f"Monitor state-wide case surge across {state}'s {state_total:,} reported NCRB cases (2020–2024).",
                        "Route financial fraud complaints within the golden hour to 1930 / CFCFRMS for immediate lien marking.",
                        "Use the national NCRB crime-head playbooks below (Computer Related Offences, Fraud, Cheating, Obscene Content, Cyber Stalking) to target dominant complaint vectors.",
                    ],
                }
            )
        for item in official_heads[:6]:
            cat_name = item["category"]
            playbook = _lookup_playbook(cat_name)
            recs.append(
                {
                    "category": cat_name,
                    "total_cases": item["total_cases"],
                    "priority": playbook["priority"],
                    "actions": playbook["actions"],
                }
            )
        return {
            "scope": {"state": state or "All", "category": category or "All"},
            "recommendations": recs,
        }

    top_cats = (
        scoped.groupby("category", as_index=False)["cases_count"]
        .sum()
        .sort_values("cases_count", ascending=False)
    )

    recs = []
    for _, row in top_cats.iterrows():
        cat_name = str(row["category"])
        cases = int(row["cases_count"])
        playbook = _lookup_playbook(cat_name)
        recs.append(
            {
                "category": cat_name,
                "total_cases": cases,
                "priority": playbook["priority"],
                "actions": playbook["actions"],
            }
        )

    return {
        "scope": {"state": state or "All", "category": category or "All"},
        "recommendations": recs,
    }
