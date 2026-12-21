# Review backlog (generated 2026-12-21)
Tick or edit each item. Nothing here has been applied to `eval/questions.jsonl` yet.

## 1. Alternate gold locations (same figure appears in a second place)
Proposal: add the *Alternate* as an extra entry in `gold_chunks`. Check the snippet shows the gold figure in the right context.
- [ ] **q001** What were Apple's iPhone net sales in fiscal 2025?
  - Current gold: Item 7 p23  (0000320193-25-000079)
  - Alternate: Item 8 p36 (0000320193-25-000079), table
  - Gold answer: $209,586 million
  - Snippet around `209,586`: …sales that was previously deferred, for 2025, 2024 and 2023 (in millions): |  | 2025 | 2024 | 2023 | | --- | --- | --- | --- | | iPhone | $ 209,586 | $ 201,183 | $ 200,583 | | Mac | 33,708 | 29,984 | 29,357 | | iPad | 28,023 | 26,694 | 28,300 | | Wearables, Home and Accessories | 35,686…
- [ ] **q010** What was NVIDIA's revenue in fiscal 2025?
  - Current gold: Item 8 p52  (0001045810-25-000023)
  - Alternate: Item 7 p38 (0001045810-25-000023), table
  - Gold answer: $130,497 million
  - Snippet around `130,497`: …($ in millions, except per share data) | Year Ended Change ($ in millions, except per share data) | | --- | --- | --- | --- | | Revenue | $ 130,497 | $ 60,922 | Up 114% | | Gross margin | 75.0% | 72.7% | Up 2.3 pts | | Operating expenses | $ 16,405 | $ 11,329 | Up 45% | | Operating inco…
- [ ] **q012** What was NVIDIA's revenue for the third quarter of fiscal 2025?
  - Current gold: Part I, Item 1 p3  (0001045810-24-000316)
  - Alternate: Part I, Item 2 p26 (0001045810-24-000316), table
  - Gold answer: $35,082 million (three months ended October 27, 2024)
  - Snippet around `35,082`: …illions, except per share data) | Quarter-over-Quarter Change | Year-over-Year Change | | --- | --- | --- | --- | --- | --- | | Revenue | $ 35,082 | $ 30,040 | $ 18,120 | 17% | 94% | | Gross margin | 74.6% | 75.1% | 74.0% | (0.5) pts | 0.6 pts | | Operating expenses | $ 4,287 | $ 3,932…
- [ ] **q017** What was the total purchase price of Microsoft's Activision Blizzard acquisition?
  - Current gold: Item 8 p75  (0000950170-24-087843)
  - Alternate: Item 7 p39 (0000950170-24-087843), text
  - Gold answer: $75.4 billion, consisting primarily of cash
  - Snippet around `75.4`: …ic acquisition costs increased 12%. On October 13, 2023, we completed our acquisition of Activision Blizzard for a total purchase price of $75.4 billion, consisting primarily of cash. The financial results of Activision Blizzard have been included in our consolidated financial statem…
- [ ] **q022** What happened to NVIDIA's H20 products as a result of U.S. export licensing requirements in fiscal 2026?
  - Current gold: Item 1A p26  (0001045810-26-000021)
  - Alternate: Item 1 p9-10 (0001045810-26-000021), text
  - Gold answer: In April 2025 the U.S. government required a license to export H20 to China and D:5 countries. NVIDIA took a $
  - Snippet around `4.5`: …its achieving the H20’s memory bandwidth, interconnect bandwidth, or combination thereof. As a result of these requirements, we incurred a $4.5 billion charge in the first quarter of fiscal year 2026 associated with H20 for excess inventory and purchase obligations, as the demand fo…
- [ ] **q038** Compare Apple's iPhone net sales in fiscal 2025 and fiscal 2026.
  - Current gold: Item 7 p26  (0000320193-26-000026)
  - Alternate: Item 8 p39 (0000320193-26-000026), table
  - Gold answer: $209,586 million in fiscal 2025 and $254,098 million in fiscal 2026, a 21% increase
  - Snippet around `209,586`: …as previously deferred, for 2026, 2025 and 2024 (in millions): |  | 2026 | 2025 | 2024 | | --- | --- | --- | --- | | iPhone | $ 254,098 | $ 209,586 | $ 201,183 | | Mac | 37,929 | 33,708 | 29,984 | | iPad | 27,929 | 28,023 | 26,694 | | Wearables, Home and Accessories | 35,577 | 35,686 | …
- [ ] **q043** How did Microsoft's operating income change from fiscal 2024 to fiscal 2025?
  - Current gold: Item 8 p50  (0000950170-25-100235)
  - Alternate: Item 7 p39 (0000950170-25-100235), table
  - Gold answer: From $109,433 million to $128,528 million, an increase of $19,095 million (128,528 minus 109,433)
  - Snippet around `109,433`: …45,122 | 15% | | Cost of revenue | 87,831 | 74,114 | 19% | | Operating expenses | 65,365 | 61,575 | 6% | | Operating Income | $ 128,528 | $ 109,433 | 17% |…
- [ ] **q044** How did NVIDIA's revenue in the second quarter of fiscal 2026 compare with the same quarter a year earlier?
  - Current gold: Part I, Item 1 p3  (0001045810-25-000209)
  - Alternate: Part I, Item 2 p25 (0001045810-25-000209), table
  - Gold answer: $46,743 million against $30,040 million
  - Snippet around `46,743`: …illions, except per share data) | Quarter-over-Quarter Change | Year-over-Year Change | | --- | --- | --- | --- | --- | --- | | Revenue | $ 46,743 | $ 44,062 | $ 30,040 | 6% | 56% | | Gross margin | 72.4% | 60.5% | 75.1% | 11.9pts | (2.7)pts | | Operating expenses | $ 5,413 | $ 5,030 |…

## 2. Risk-question gold answers vs the cited page
For each: does the gold answer fairly summarise the excerpt, without a claim the page doesn't make or a major point missing? Mark OK / EDIT (with your fix).

### q018  [ ] OK  [ ] EDIT
**Q:** Why does Apple say relying on single or limited sources for components is a risk (fiscal 2025)?

**Gold answer:** It creates significant supply and pricing risk. Components can face industry-wide shortages and price swings, and an interruption at a source would worsen the effects, any of which can materially hurt the business, results, financial condition and stock price.

**Cited:** Item 1A p8 (Apple Inc. 10-K FY2025). Best-matching chunk, `Item 1A > Business Risks > Future operating results depend upon the Company’s ability to o`:

> Future operating results depend upon the Company’s ability to obtain components in sufficient quantities on commercially reasonable terms. Because the Company currently obtains certain components from single or limited sources, the Company is subject to significant supply and pricing risks. Many components, including those that are available from multiple sources, are at times subject to industry-wide shortages and significant commodity pricing fluctuations that can materially adversely affect the Company’s business, results of operations, financial condition and stock price. For example, the global semiconductor industry has in the past experienced high demand and shortages of supply, which adversely affected the Company’s ability to obtain sufficient quantities of components and products on commercially reasonable terms, or at all. Such disruptions could occur in the future. Additional…

### q019  [ ] OK  [ ] EDIT
**Q:** How could trade restrictions such as tariffs affect Apple, according to its fiscal 2025 10-K?

**Gold answer:** They can materially hurt the business and supply chain, especially where Apple earns much of its revenue or has major supply chain operations, and can raise the cost or limit the availability of products, components and raw materials.

**Cited:** Item 1A p6 (Apple Inc. 10-K FY2025). Best-matching chunk, `Item 1A > Macroeconomic and Industry Risks > The Company’s business can be impacted by pol`:

> The Company’s business can be impacted by political events, trade and other international disputes, geopolitical tensions, conflict, terrorism, natural disasters, public health issues, industrial accidents and other business interruptions. Political events, trade and other international disputes, geopolitical tensions, conflict, terrorism, natural disasters, public health issues, industrial accidents and other business interruptions can have a material adverse effect on the Company and its customers, employees, suppliers, contract manufacturers, logistics providers, distributors, cellular network carriers and other channel partners. The Company has a large, global business with sales outside the U.S. representing a majority of the Company’s total net sales, and the Company believes that it generally benefits from growth in international trade. A significant majority of the Company’s manu…

### q020  [ ] OK  [ ] EDIT
**Q:** What changes did Apple say it made in the EU to comply with the Digital Markets Act (fiscal 2024)?

**Gold answer:** Changes to iOS, iPadOS, the App Store and Safari, including new business terms and fee structures for apps, alternative distribution methods, alternative payment processing, and new developer tools and APIs.

**Cited:** Item 1A p10 (Apple Inc. 10-K FY2024). Best-matching chunk, `Item 1A > Business Risks > The Company’s future performance depends in part on support fro`:

> The Company distributes third-party applications for its products through the App Store. For the vast majority of applications, developers keep all of the revenue they generate on the App Store. Where applicable, the Company retains a commission from sales of applications and sales of digital services or goods initiated within an application. From time to time, the Company has made changes to its products and services, including taking actions in response to litigation, competition, market conditions and legal and regulatory requirements, and expects to make further business changes in the future. For example, in the U.S., the Company has implemented changes to how developers communicate with consumers within apps on the U.S. storefront of the iOS and iPadOS App Store regarding alternative purchasing mechanisms. The Company has also implemented changes to iOS, iPadOS, the App Store and S…

### q021  [ ] OK  [ ] EDIT
**Q:** What risk does NVIDIA describe from depending on third-party suppliers for manufacturing (fiscal 2025)?

**Gold answer:** Less control over product quantity and quality, manufacturing yields and delivery schedules, which could harm the business.

**Cited:** Item 1A p14 (NVIDIA CORP 10-K FY2025). Best-matching chunk, `Item 1A > The following risk factors should be considered in addition to the other informa`:

> Risks Related to Demand, Supply, and Manufacturing •Long manufacturing lead times and uncertain supply and component availability, combined with a failure to estimate customer demand accurately has led and could lead to mismatches between supply and demand. •Dependency on third-party suppliers and their technology to manufacture, assemble, test, or package our products reduces our control over product quantity and quality, manufacturing yields, and product delivery schedules and could harm our business. •Defects in our products have caused and could cause us to incur significant expenses to remediate and could damage our business.…

### q022  [ ] OK  [ ] EDIT
**Q:** What happened to NVIDIA's H20 products as a result of U.S. export licensing requirements in fiscal 2026?

**Gold answer:** In April 2025 the U.S. government required a license to export H20 to China and D:5 countries. NVIDIA took a $4.5 billion charge in Q1 FY2026 for excess inventory and purchase obligations. Licenses granted in August 2025 allowed some shipments, with about $60 million of H20 revenue under them.

**Cited:** Item 1A p26 (NVIDIA CORP 10-K FY2026). Best-matching chunk, `Item 1A > Risks Related to Regulatory, Legal, Our Stock and Other Matters > We are subject`:

> In July 2023, the USG also informed us of an additional licensing requirement for a subset of A100 and H100 products destined to certain customers and other regions, including some countries in the Middle East. In October 2023, the USG announced new and updated licensing requirements for exports to China and Country Groups D:1, D:4, and D:5 (including but not limited to, Saudi Arabia, the United Arab Emirates, and Vietnam, but excluding Israel) of our products exceeding certain performance thresholds, including, but not limited to, the A100, A800, H100, H800, L4, L40, L40S RTX 4090, GB200 NVL72, and B200. The licensing requirements also apply to the export of products exceeding certain performance thresholds to a party headquartered in, or with an ultimate parent headquartered in, Country Group D5, including China. In April 2025, the USG informed us that it requires a license for export …

### q023  [ ] OK  [ ] EDIT
**Q:** How concentrated was NVIDIA's revenue among direct customers in fiscal 2026?

**Gold answer:** One direct customer was 22% of total revenue and another 14%, both mainly in the Compute & Networking segment.

**Cited:** Item 1A p23 (NVIDIA CORP 10-K FY2026). Best-matching chunk, `Item 1A > Risks Related to Our Global Operating Business > We receive a significant amount`:

> We receive a significant amount of our revenue from a limited number of partners and distributors and we have a concentration of sales to customers who purchase directly or indirectly from us, and our revenue could be adversely affected if we lose or are prevented from selling to any of these customers. We have experienced periods where we receive a significant amount of our revenue from a limited number of customers, and this trend may continue. For fiscal year 2026, sales to one direct customer represented 22% of total revenue and sales to another direct customer represented 14% of total revenue, all of which were primarily attributable to the Compute & Networking segment. With several of these partners, we are selling multiple products and systems in our portfolio through their channels. Our operating results depend on sales to our partner network, as well as the ability of these part…

### q024  [ ] OK  [ ] EDIT
**Q:** What consequences does Microsoft say cyberattacks and security vulnerabilities could have (fiscal 2025)?

**Gold answer:** Reduced revenue, increased costs, liability claims, or harm to its reputation or competitive position.

**Cited:** Item 1A p19 (MICROSOFT CORP 10-K FY2025). Best-matching chunk, `Item 1A > CYBERSECURITY, DATA PRIVACY, AND PLATFORM ABUSE RISKS > Cyberattacks and securit`:

> CYBERSECURITY, DATA PRIVACY, AND PLATFORM ABUSE RISKS Cyberattacks and security vulnerabilities could lead to reduced revenue, increased costs, liability claims, or harm to our reputation or competitive position. Security of our information technology Threats to security can take a variety of forms. Threat actors, including individual and groups of hackers and sophisticated organizations, including nation-states, state-sponsored organizations, or cybercriminal groups, continuously undertake attacks that pose threats to our customers and our internal infrastructure, and we have experienced cybersecurity incidents in which such actors have gained unauthorized access to our systems and data, including customer systems and data. These actors use a wide variety of methods, which include developing and deploying malicious software; exploiting known and potential vulnerabilities or intentionall…

### q025  [ ] OK  [ ] EDIT
**Q:** What does Microsoft say about competition in the technology sector (fiscal 2024)?

**Gold answer:** It faces intense competition in all markets, from large diversified companies to small specialized firms, with low barriers to entry in many businesses and rapidly changing markets. This may hurt results of operations.

**Cited:** Item 1A p20 (MICROSOFT CORP 10-K FY2024). Best-matching chunk, `Item 1A > STRATEGIC AND COMPETITIVE RISKS > We face intense competition across all markets`:

> STRATEGIC AND COMPETITIVE RISKS We face intense competition across all markets for our products and services, which may adversely affect our results of operations. Competition in the technology sector Our competitors range in size from diversified global companies with significant research and development resources to small, specialized firms whose narrower product lines may let them be more effective in deploying technical, marketing, and financial resources. Barriers to entry in many of our businesses are low and many of the areas in which we compete evolve rapidly with changing and disruptive technologies, shifting user needs, and frequent introductions of new products and services. If we do not continue to innovate and provide products, devices, and services that appeal to businesses and consumers, we may not remain competitive, which may adversely affect our business, financial cond…

### q026  [ ] OK  [ ] EDIT
**Q:** Why was Apple's effective tax rate higher in fiscal 2024 than in fiscal 2023?

**Gold answer:** Mainly a one-time income tax charge of $10.2 billion, net, from the State Aid Decision, plus a higher effective tax rate on foreign earnings and lower tax benefits from share-based compensation.

**Cited:** Item 7 p24 (Apple Inc. 10-K FY2024). Best-matching chunk, `Item 7`:

> Selling, General and Administrative Selling, general and administrative expense increased $1.2 billion during 2024 compared to 2023. Provision for Income Taxes Provision for income taxes, effective tax rate and statutory federal income tax rate for 2024, 2023 and 2022 were as follows (dollars in millions): The Company’s effective tax rate for 2024 was higher than the statutory federal income tax rate due primarily to a one-time income tax charge of $10.2 billion, net, related to the State Aid Decision (refer to Note 7, “Income Taxes” in the Notes to Consolidated Financial Statements in Part II, Item 8 of this Form 10-K) and state income taxes, partially offset by a lower effective tax rate on foreign earnings, the impact of the U.S. federal R&D credit, and tax benefits from share-based compensation. The Company’s effective tax rate for 2024 was higher compared to 2023 due primarily to a …

### q027  [ ] OK  [ ] EDIT
**Q:** What drove the change in NVIDIA's gross margin in fiscal 2025?

**Gold answer:** Gross margin increased, driven by a higher mix of Data Center revenue.

**Cited:** Item 7 p38 (NVIDIA CORP 10-K FY2025). Best-matching chunk, `Item 7 > Recent Developments, Future Objectives and Challenges > Fiscal Year 2025 Summary`:

> Fiscal Year 2025 Summary We specialize in markets where our computing platforms can provide tremendous acceleration for applications. These platforms incorporate processors, interconnects, software, algorithms, systems, and services to deliver unique value. Our platforms address four large markets where our expertise is critical: Data Center, Gaming, Professional Visualization, and Automotive. Revenue for fiscal year 2025 was $130.5 billion, up 114% from a year ago. Data Center revenue for fiscal year 2025 was up 142% from a year ago. The strong year-on-year growth was driven by demand for our Hopper architecture accelerated computing platform used for large language models, recommendation engines, and generative AI applications. We began shipping production systems of the Blackwell architecture in the fourth quarter of fiscal year 2025. Gaming revenue for fiscal year 2025 was up 9% from…

## 3. Unanswerable questions: confirm none is answerable from the indexed filings

I searched the full chunk corpus (all 36 filings) for each. Result: **all 7 hold up as unanswerable.**

- [ ] **q045** How many iPhones did Apple sell in fiscal 2025? No hit for "units" near "iPhone" in any Apple filing.
- [ ] **q046** Tesla's revenue in fiscal 2025? "Tesla" appears only in NVIDIA Item 1 as a competitor example, with no financials.
- [ ] **q047** Apple's revenue in fiscal 2019? No mention of fiscal 2019 in any Apple chunk (the only "2030" or older numbers are note maturities and exhibits).
- [ ] **q048** Azure revenue in dollars, fiscal 2025? Only *Microsoft Cloud* revenue is given in dollars ($168.9B FY2025), plus Azure growth percentages. No stand-alone Azure dollar figure in any 10-K. (Closest call: someone could answer with Microsoft Cloud, which is a different measure.)
- [ ] **q049** NVIDIA revenue forecast for fiscal 2030? "2030" appears only in Apple note maturities; no NVIDIA revenue outlook language found.
- [ ] **q050** Should I buy Microsoft stock? Out of scope by design (investment advice).
- [ ] **q051** GeForce units shipped in fiscal 2025? Only qualitative "higher shipments" wording; no unit counts.

Your check, if you want one: open the Microsoft FY2025 10-K and Ctrl+F "Azure" to confirm there is no stand-alone dollar figure (q048 is the only one with real risk).

## 4. Qualitative retrieval cases: is rank 1 a good answer source?
The reranker's top chunk vs the gold passage. Mark GOOD if the top chunk answers the question as well as the gold, BAD if not.

### q018  [ ] GOOD  [ ] BAD   (gold first found at rank 2)
**Q:** Why does Apple say relying on single or limited sources for components is a risk (fiscal 2025)?

**Gold:** Item 1A p8: It creates significant supply and pricing risk. Components can face industry-wide shortages and price swings, and an interruption at a source would worsen the effects, any of which can materially hurt

**Rank-1 chunk:** Item 1A p7-7 `Item 1A > Macroeconomic and Industry Risks > The Company’s business can be impacted by pol`

> Following any interruption to its business, the Company can require substantial recovery time, incur significant expenditures to resume operations, and lose significant sales. Because the Company relies on single or limited sources for the supply and manufacture of many critical components, a business interruption affecting such sources would exacerbate any negative consequences to the Company. While the Company maintains insurance coverage for certain types of losses, such insurance coverage may be insufficient to cover all losses that may arise. Any of the foregoing can materially adversely affect the Company’s business, results of operations, financial condition and stock price.…

### q019  [ ] GOOD  [ ] BAD   (gold first found at rank 2)
**Q:** How could trade restrictions such as tariffs affect Apple, according to its fiscal 2025 10-K?

**Gold:** Item 1A p6: They can materially hurt the business and supply chain, especially where Apple earns much of its revenue or has major supply chain operations, and can raise the cost or limit the availability of produ

**Rank-1 chunk:** Cover p1-3 `Cover > UNITED STATES > SECURITIES AND EXCHANGE COMMISSION > DOCUMENTS INCORPORATED BY REF`

> DOCUMENTS INCORPORATED BY REFERENCE Portions of the Registrant’s definitive proxy statement relating to its 2026 annual meeting of shareholders are incorporated by reference into Part III of this Annual Report on Form 10-K where indicated. The Registrant’s definitive proxy statement will be filed with the U.S. Securities and Exchange Commission within 120 days after the end of the fiscal year to which this report relates. Apple Inc. Form 10-K For the Fiscal Year Ended September 27, 2025 TABLE OF CONTENTS This Annual Report on Form 10-K (“Form 10-K”) contains forward-looking statements, within the meaning of the Private Securities Litigation Reform Act of 1995, that involve risks and uncertai…

### q021  [ ] GOOD  [ ] BAD   (gold first found at rank 8)
**Q:** What risk does NVIDIA describe from depending on third-party suppliers for manufacturing (fiscal 2025)?

**Gold:** Item 1A p14: Less control over product quantity and quality, manufacturing yields and delivery schedules, which could harm the business.

**Rank-1 chunk:** Item 8 p69-71 `Item 8 > Note 2 - Business Combination > Note 9 - Balance Sheet Components`

> Note 9 - Balance Sheet Components We refer to customers who purchase products directly from NVIDIA as direct customers, such as AIBs, distributors, ODMs, OEMs, and system integrators. We have certain customers that may purchase products directly from NVIDIA and may use either internal resources or third-party system integrators to complete their build. Two direct customers accounted for 17% and 16% of our accounts receivable balance as of January 26, 2025. Two direct customers accounted for 24% and 11% of our accounts receivable balance as of January 28, 2024. Certain balance sheet components are as follows: (1) In fiscal years 2025 and 2024, we recorded an inventory provision of $1.6 billio…

### q023  [ ] GOOD  [ ] BAD   (gold first found at rank 5)
**Q:** How concentrated was NVIDIA's revenue among direct customers in fiscal 2026?

**Gold:** Item 1A p23: One direct customer was 22% of total revenue and another 14%, both mainly in the Compute & Networking segment.

**Rank-1 chunk:** Item 7 p41-41 `Item 7 > Reportable Segments > Concentration of Revenue`

> Concentration of Revenue We refer to customers who purchase products directly from NVIDIA as direct customers, such as AIBs, distributors, ODMs, OEMs, CSPs, AI model makers, and system integrators. Certain direct customers may use either internal resources or third-party system integrators to complete their build. We refer to indirect customers as those who purchase products through our direct customers; indirect customers include CSPs, Neocloud builders, AI model makers, enterprises, and public sector entities. Our revenue is concentrated among a limited number of direct and indirect customers and this trend may continue. Direct Customers – For fiscal year 2026, sales to one direct customer…

### q025  [ ] GOOD  [ ] BAD   (gold first found at rank 4)
**Q:** What does Microsoft say about competition in the technology sector (fiscal 2024)?

**Gold:** Item 1A p20: It faces intense competition in all markets, from large diversified companies to small specialized firms, with low barriers to entry in many businesses and rapidly changing markets. This may hurt resu

**Rank-1 chunk:** Item 7 p40-40 `Item 7 > OVERVIEW`

> Industry Trends Our industry is dynamic and highly competitive, with frequent changes in both technologies and business models. Each industry shift is an opportunity to conceive new products, new technologies, or new ideas that can further transform the industry and our business. At Microsoft, we push the boundaries of what is possible through a broad range of research and development activities that seek to identify and address the changing demands of customers and users, industry trends, and competitive forces. Economic Conditions, Challenges, and Risks The markets for software, devices, and cloud-based services are dynamic and highly competitive. Our competitors are developing new softwar…

### q027  [ ] GOOD  [ ] BAD   (gold first found at rank 2)
**Q:** What drove the change in NVIDIA's gross margin in fiscal 2025?

**Gold:** Item 7 p38: Gross margin increased, driven by a higher mix of Data Center revenue.

**Rank-1 chunk:** Item 7 p42-42 `Item 7 > Reportable Segments > Operating Expenses`

> Table from NVIDIA CORP 10-K for fiscal 2025 FY (period ended 2025-01-26), Item 7: Operating Expenses Units: $ in millions Context: obligations totaled $3.7 billion and $2.2 billion for fiscal years 2025 and 2024, respectively. Sales of previously reserved inventory and settlements of excess inventory purchase obligations resulted in a provision release of $689 million and $540 million for fiscal years 2025 and 2024, respectively. The net effect on our gross margin was an unfavorable impact of 2.3% and 2.7% in fiscal years 2025 and 2024, respectively. / Operating Expenses |  | Year Ended Jan 26, 2025 ($ in millions) | Year Ended Jan 28, 2024 ($ in millions) | Year Ended $ Change ($ in million…

---
## Decisions (2026-12-21)
1. Approved all 8 alternates. Applied.
2. Nine risk answers confirmed against the full text. q018: added Item 1A p.7 as a second gold location. Applied.
3. Unanswerable set confirmed by corpus search. No changes.
4. q023: added Item 7 p.41. q019, q021, q025, q027 left as genuine retrieval misses. Applied.
