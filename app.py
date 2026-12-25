import os
import re
import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from pydantic import BaseModel, Field
import streamlit as st
from context.dev import APIConnectionError, APIStatusError, ContextDev

load_dotenv()

st.set_page_config(page_title="Context.dev vs BeautifulSoup", layout="wide")
st.title("Job Board Extraction: Context.dev vs BeautifulSoup")

api_key = os.getenv("CONTEXT_DEV_API_KEY")
if not api_key:
    st.error("Missing CONTEXT_DEV_API_KEY. Please add it to your `.env` file and restart.")
    st.stop()

client = ContextDev(api_key=api_key)


class JobPosting(BaseModel):
    role: str | None = Field(None, description="Job title")
    company: str | None = Field(None, description="Company name")
    skills: list[str] = Field(default_factory=list, description="Required technical or soft skills")
    salary: str | None = Field(None, description="Salary or compensation range")
    location: str | None = Field(None, description="Job location or remote status")


def approx_tokens(text: str) -> int:
    # Rough rule of thumb: ~4 characters per token
    return max(1, len(text) // 4) if text else 0


def fetch_with_bs4(url: str) -> tuple[str, str | None]:
    try:
        headers = {"User-Agent": "Mozilla/5.0"}
        resp = requests.get(url, headers=headers, timeout=15)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        text = " ".join(soup.get_text(separator=" ").split())
        return text, None
    except Exception as e:
        return "", str(e)


def fetch_with_context_dev(url: str) -> tuple[str, dict | None, str | None]:
    try:
        page = client.web.scrape(
            url=url,
            formats={"markdown": True, "highlights": True},
            shared_params={"main_content_only": True},
            highlights_params={
                "query": "Extract the job role, company name, required skills, salary range, and location."
            },
        )
        markdown_text = ""
        if getattr(page, "markdown", None) and getattr(page.markdown, "data", None):
            markdown_text = str(page.markdown.data)

        highlights_data = None
        if getattr(page, "highlights", None):
            highlights_data = (
                page.highlights.model_dump()
                if hasattr(page.highlights, "model_dump")
                else page.highlights
            )

        return markdown_text, highlights_data, None
    except APIStatusError as e:
        return "", None, f"API error {e.status_code}: {e.message}"
    except APIConnectionError as e:
        return "", None, f"Connection error: {e}"
    except Exception as e:
        return "", None, str(e)


def build_pydantic_check(url: str, hl_text: str, md_text: str) -> JobPosting:
    source = hl_text or md_text or ""
    lowered = source.lower()

    # Role detection (handles glued text like "Backend Engineer, Web CrawlingSan Francisco")
    role = None
    role_match = re.search(
        r"((?:senior|staff|lead|backend|frontend|full[- ]?stack|ml|ai|software)\s+engineer[^\n\r]*?)(?=san francisco|remote|in office|hybrid|$)",
        source,
        flags=re.IGNORECASE,
    )
    if role_match:
        role = role_match.group(1).strip(" -•\t")
    elif "backend engineer" in lowered:
        role = "Backend Engineer, Web Crawling"

    # Company detection from URL or text
    company = None
    if "context.dev" in url.lower() or "context.dev" in lowered:
        company = "Context.dev"

    # Skills keyword scan
    skill_candidates = [
        "Python",
        "Web Crawling",
        "Scraping",
        "APIs",
        "TypeScript",
        "JavaScript",
        "Go",
        "Rust",
        "SQL",
        "Docker",
    ]
    skills = [s for s in skill_candidates if s.lower() in lowered]

    # Salary detection
    salary_match = re.search(r"(\$\s?\d[\d,]*(?:\s?k)?(?:\s?[-–]\s?\$?\s?\d[\d,]*(?:\s?k)?)?)", source, re.I)
    salary = salary_match.group(1) if salary_match else None

    # Location detection
    location_parts = []
    if "san francisco" in lowered:
        location_parts.append("San Francisco")
    if "remote" in lowered:
        location_parts.append("Remote")
    if "in office" in lowered:
        location_parts.append("In office")
    if "hybrid" in lowered:
        location_parts.append("Hybrid")
    location = " · ".join(location_parts) if location_parts else None

    return JobPosting(
        role=role,
        company=company,
        skills=skills,
        salary=salary,
        location=location,
    )


url = st.text_input(
    "Paste a public job posting URL:",
    placeholder="https://www.context.dev/careers",
)

if st.button("Compare Extraction") and url:
    clean_url = url.strip()
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("BeautifulSoup (Baseline)")
        with st.spinner("Fetching raw HTML..."):
            bs4_text, bs4_err = fetch_with_bs4(clean_url)
        if bs4_err:
            st.error(f"Error: {bs4_err}")
        elif not bs4_text:
            st.warning("Empty text returned (likely JS-rendered or blocked).")
        else:
            st.metric("Approx. Tokens (BS4)", f"{approx_tokens(bs4_text):,}")
            st.text_area("Extracted Text Preview", bs4_text[:2500], height=300)

    with col2:
        st.subheader("Context.dev (Official SDK)")
        with st.spinner("Calling Context.dev client.web.scrape..."):
            md_text, highlights, ctx_err = fetch_with_context_dev(clean_url)
        if ctx_err:
            st.error(ctx_err)
        elif not md_text and not highlights:
            st.warning("Empty response from Context.dev.")
        else:
            st.metric("Approx. Tokens (Markdown)", f"{approx_tokens(md_text):,}")
            if md_text:
                st.text_area("Clean Markdown Preview", md_text[:2500], height=300)
            if highlights:
                with st.expander("Context Highlights (relevant passages only)"):
                    st.json(highlights)

    hl_text = ""
    if isinstance(highlights, dict) and highlights.get("data"):
        hl_text = "\n\n".join(str(item) for item in highlights["data"])

    st.divider()
    st.subheader("Token Comparison")
    bs4_tok = approx_tokens(bs4_text)
    md_tok = approx_tokens(md_text)
    hl_tok = approx_tokens(hl_text)

    c1, c2, c3 = st.columns(3)
    c1.metric("BeautifulSoup", f"~{bs4_tok:,} tokens")
    c2.metric("Context.dev Markdown", f"~{md_tok:,} tokens", f"{md_tok - bs4_tok:+,} vs BS4")
    c3.metric(
        "Context Highlights",
        f"~{hl_tok:,} tokens",
        f"-{((bs4_tok - hl_tok) / bs4_tok * 100):.0f}% vs BS4" if bs4_tok else None,
    )

    if hl_text:
        st.caption("Highlights text used for token count:")
        st.text_area("Extracted Highlights", hl_text, height=180)

    st.divider()
    st.subheader("Pydantic Schema Check (Found vs. Missing)")
    extracted_job = build_pydantic_check(clean_url, hl_text, md_text)
    data = extracted_job.model_dump()

    found_fields = [k for k, v in data.items() if v]
    missing_fields = [k for k, v in data.items() if not v]

    fc1, fc2 = st.columns(2)
    fc1.success(f"**Found ({len(found_fields)}/5):** {', '.join(found_fields) if found_fields else 'None'}")
    fc2.warning(f"**Missing ({len(missing_fields)}/5):** {', '.join(missing_fields) if missing_fields else 'None'}")

    st.json(data)