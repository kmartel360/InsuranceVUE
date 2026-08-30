\# Agency Management System (AMS) Architecture \& Data Structure Blueprint



This document captures the comprehensive architectural blueprints, database schemas, and rule-engine strategies developed for a modern, enterprise-grade Agency Management System (AMS). 



\---



\## 1. Core Architectural Strategy: The Modular Monolith



To avoid the immense data-consistency challenges of microservices while ensuring long-term scalability, the system is designed as a \*\*Modular Monolith\*\* with an \*\*Event-Driven Financial Core\*\*. 

\* \*\*Atomic Transactions:\*\* Ensures that critical operations—such as creating a policy version, executing commission splits, and logging ledger entries—succeed or fail together cleanly inside a single database boundary.

\* \*\*Separation of Concerns:\*\* Business logic is compartmentalized into clean modules (Account Management, Risk Validation, Financial Ledger, Commission Engine), running on top of a single unified production database.



\---



d (

&#x20;   PolicyVersionID INT NOT NULL FOREIGN KEY REFERENCES Policy\_Version(PolicyVersionID),

&#x20;   PartyID INT NOT NULL FOREIGN KEY REFERENCES Party(PartyID),

&#x20;   IsPrimary BOOLEAN DEFAULT FALSE,

&#x20;   PRIMARY KEY (PolicyVersionID, PartyID)

);



CREATE TABLE Policy\_Driver (

&#x20;   PolicyVersionID INT NOT NULL FOREIGN KEY REFERENCES Policy\_Version(PolicyVersionID),

&#x20;   DriverID INT NOT NULL FOREIGN KEY REFERENCES Driver\_Profile(DriverID),

&#x20;   PRIMARY KEY (PolicyVersionID, DriverID)

);



\-- ====================================================================

\-- 3. POLYMORPHIC RISK ASSET LAYER \& DYNAMIC CATALOG

\-- ====================================================================



CREATE TABLE Coverage\_Master\_Catalog (

&#x20;   CoverageCode VARCHAR(50) PRIMARY KEY, -- e.g., 'COLLISION', 'SEWER\_BU'

&#x20;   DefaultName VARCHAR(255) NOT NULL

);



CREATE TABLE Carrier\_Allowed\_Coverage (

&#x20;   CarrierCoverageID INT PRIMARY KEY,

&#x20;   CarrierID VARCHAR(50) NOT NULL,

&#x20;   PolicyLineType VARCHAR(50) NOT NULL,

&#x20;   CoverageCode VARCHAR(50) NOT NULL FOREIGN KEY REFERENCES Coverage\_Master\_Catalog(CoverageCode),

&#x20;   IsOptional BOOLEAN DEFAULT TRUE,

&#x20;   AllowedLimitTypes TEXT -- Stores standard JSON configurations: \["Flat", "Pct"]

);



CREATE TABLE Risk\_Asset (

&#x20;   RiskAssetID INT PRIMARY KEY,

&#x20;   PolicyVersionID INT NOT NULL FOREIGN KEY REFERENCES Policy\_Version(PolicyVersionID),

&#x20;   AssetType VARCHAR(50) CHECK (AssetType IN ('Vehicle', 'Property', 'Business\_Location'))

);



CREATE TABLE Vehicle\_Risk\_Detail (

&#x20;   RiskAssetID INT PRIMARY KEY FOREIGN KEY REFERENCES Risk\_Asset(RiskAssetID),

&#x20;   OwnerPartyID INT NOT NULL FOREIGN KEY REFERENCES Party(PartyID),

&#x20;   VIN VARCHAR(17) NOT NULL,

&#x20;   Make VARCHAR(50),

&#x20;   Model VARCHAR(50),

&#x20;   Year INT

);



CREATE TABLE Property\_Risk\_Detail (

&#x20;   RiskAssetID INT PRIMARY KEY FOREIGN KEY REFERENCES Risk\_Asset(RiskAssetID),

&#x20;   ConstructionType VARCHAR(100),

&#x20;   RoofYear INT,

&#x20;   NumberOfStories INT,

&#x20;   SquareFootage INT,

&#x20;   OccupancyType VARCHAR(50)

);



CREATE TABLE Asset\_Coverage (

&#x20;   AssetCoverageID INT PRIMARY KEY,

&#x20;   RiskAssetID INT NOT NULL FOREIGN KEY REFERENCES Risk\_Asset(RiskAssetID),

&#x20;   CoverageCode VARCHAR(50) NOT NULL FOREIGN KEY REFERENCES Coverage\_Master\_Catalog(CoverageCode),

&#x20;   LimitAmount DECIMAL(15,2),

&#x20;   LimitType VARCHAR(50), -- e.g., 'Replacement Cost', 'Actual Cash Value'

&#x20;   DeductibleAmount DECIMAL(10,2),

&#x20;   PremiumAllocated DECIMAL(10,2) NOT NULL

);



\-- ====================================================================

\-- 4. RULES-ENGINE CONFIGURATION TABLES

\-- ====================================================================



CREATE TABLE Branch\_Brokerage\_Agreement (

&#x20;   BranchAgreementID INT PRIMARY KEY,

&#x20;   BranchID INT NOT NULL FOREIGN KEY REFERENCES Branch(BranchID),

&#x20;   BrokerageID INT NOT NULL FOREIGN KEY REFERENCES Brokerage(BrokerageID),

&#x20;   BrokerageSharePct DECIMAL(5,2) NOT NULL, -- e.g., 10.00% Top-line cut

&#x20;   BranchSharePct DECIMAL(5,2) NOT NULL     -- e.g., 90.00% Leftover slice

);



CREATE TABLE Producer\_Agreement\_Profile (

&#x20;   ProfileID INT PRIMARY KEY,

&#x20;   ProducerID INT NOT NULL FOREIGN KEY REFERENCES Producer(ProducerID),

&#x20;   ProfileName VARCHAR(255) NOT NULL

);## 2. Relational \& Polymorphic Database Schema



The core database design implements \*\*Temporal Versioning\*\* (Endorsement Logging) to preserve historical data perfectly, alongside a \*\*Polymorphic Risk Asset Layer\*\* to support highly varied, carrier-specific line types (Auto, Home, Commercial) without hardcoding columns.



\### SQL DDL Specification



```sql

\-- ====================================================================

\-- 1. CORE SYSTEM PORTFOLIO \& ENTITY TABLES

\-- ====================================================================



CREATE TABLE Brokerage (

&#x20;   BrokerageID INT PRIMARY KEY,

&#x20;   BrokerageName VARCHAR(255) NOT NULL

);



CREATE TABLE Branch (

&#x20;   BranchID INT PRIMARY KEY,

&#x20;   BrokerageID INT NOT NULL FOREIGN KEY REFERENCES Brokerage(BrokerageID),

&#x20;   BranchName VARCHAR(255) NOT NULL

);



CREATE TABLE Producer (

&#x20;   ProducerID INT PRIMARY KEY,

&#x20;   FirstName VARCHAR(100) NOT NULL,

&#x20;   LastName VARCHAR(100) NOT NULL

);



CREATE TABLE Account (

&#x20;   AccountID INT PRIMARY KEY,

&#x20;   AccountNumber VARCHAR(50) UNIQUE NOT NULL,

&#x20;   CreatedTimestamp TIMESTAMP DEFAULT CURRENT\_TIMESTAMP

);



CREATE TABLE Party (

&#x20;   PartyID INT PRIMARY KEY,

&#x20;   PartyType VARCHAR(20) CHECK (PartyType IN ('Individual', 'Corporation')),

&#x20;   LegalName VARCHAR(255) NOT NULL,

&#x20;   TaxID\_SSN VARCHAR(11) -- SSN for Individuals, EIN for Businesses

);



CREATE TABLE Driver\_Profile (

&#x20;   DriverID INT PRIMARY KEY,

&#x20;   PartyID INT UNIQUE NOT NULL FOREIGN KEY REFERENCES Party(PartyID),

&#x20;   LicenseNumber VARCHAR(50) NOT NULL,

&#x20;   LicenseState VARCHAR(2) NOT NULL

);



\-- ====================================================================

\-- 2. POLICY LAYER WITH TEMPORAL VERSIONING

\-- ====================================================================



CREATE TABLE Policy (

&#x20;   PolicyID INT PRIMARY KEY,

&#x20;   AccountID INT NOT NULL FOREIGN KEY REFERENCES Account(AccountID),

&#x20;   CarrierID VARCHAR(50) NOT NULL, -- e.g., 'AVIVA', 'INTACT'

&#x20;   PolicyNumber VARCHAR(50) UNIQUE NOT NULL,

&#x20;   PolicyLineType VARCHAR(50) NOT NULL, -- e.g., 'Auto', 'Home', 'CGL'

&#x20;   OriginalInceptionDate DATE NOT NULL

);



CREATE TABLE Policy\_Version (

&#x20;   PolicyVersionID INT PRIMARY KEY,

&#x20;   PolicyID INT NOT NULL FOREIGN KEY REFERENCES Policy(PolicyID),

&#x20;   VersionNumber INT NOT NULL,

&#x20;   TransactionType VARCHAR(50) CHECK (TransactionType IN ('New Business', 'Renewal', 'Policy Change', 'Cancellation', 'Reinstatement')),

&#x20;   EffectiveDate DATE NOT NULL,

&#x20;   ExpirationDate DATE, -- NULL signifies the currently active live version

&#x20;   SystemTimestamp TIMESTAMP DEFAULT CURRENT\_TIMESTAMP NOT NULL,

&#x20;   CreatedBy VARCHAR(100) NOT NULL

);



\-- Intersections map to the specific version rather than the base policy

CREATE TABLE Policy\_Named\_Insure



CREATE TABLE Agreement\_Rule (

&#x20;   RuleID INT PRIMARY KEY,

&#x20;   ProfileID INT NOT NULL FOREIGN KEY REFERENCES Producer\_Agreement\_Profile(ProfileID),

&#x20;   TransactionType VARCHAR(50) NOT NULL, -- 'New Business', 'Renewal', 'Policy Change', 'Cancellation'

&#x20;   PolicyLineType VARCHAR(50),          -- Null fallback applies to all lines

&#x20;   CarrierID VARCHAR(50),               -- Null fallback applies to all carriers

&#x20;   ProducerSharePct DECIMAL(5,2) NOT NULL,

&#x20;   AllowChargeback BOOLEAN DEFAULT TRUE NOT NULL

);



CREATE TABLE Policy\_Version\_Producer (

&#x20;   PolicyVersionID INT NOT NULL FOREIGN KEY REFERENCES Policy\_Version(PolicyVersionID),

&#x20;   ProducerID INT NOT NULL FOREIGN KEY REFERENCES Producer(ProducerID),

&#x20;   BranchID INT NOT NULL FOREIGN KEY REFERENCES Branch(BranchID),

&#x20;   ProducerSplitPct DECIMAL(5,2) DEFAULT 100.00 NOT NULL, -- For multi-producer split policies

&#x20;   PRIMARY KEY (PolicyVersionID, ProducerID)

);



\-- ====================================================================

\-- 5. IMMUTABLE FINANCIAL TRANSACTION LEDGERS

\-- ====================================================================



CREATE TABLE Policy\_Financial\_Ledger (

&#x20;   TransactionID INT PRIMARY KEY,

&#x20;   PolicyVersionID INT NOT NULL FOREIGN KEY REFERENCES Policy\_Version(PolicyVersionID),

&#x20;   PostDate DATE NOT NULL,

&#x20;   SystemTimestamp TIMESTAMP DEFAULT CURRENT\_TIMESTAMP NOT NULL,

&#x20;   GrossPremium DECIMAL(15,2) NOT NULL,

&#x20;   CarrierCommissionAmount DECIMAL(15,2) NOT NULL

);



CREATE TABLE Commission\_Allocation\_Ledger (

&#x20;   AllocationID INT PRIMARY KEY,

&#x20;   TransactionID INT NOT NULL FOREIGN KEY REFERENCES Policy\_Financial\_Ledger(TransactionID),

&#x20;   ProducerID INT, -- Null implies pure branch house business

&#x20;   BranchID INT NOT NULL FOREIGN KEY REFERENCES Branch(BranchID),

&#x20;   BrokerageID INT NOT NULL FOREIGN KEY REFERENCES Brokerage(BrokerageID),

&#x20;   AllocatedAmount DECIMAL(15,2) NOT NULL,

&#x20;   AllocationType VARCHAR(50) CHECK (AllocationType IN ('Producer Share', 'Branch Share', 'Brokerage Corporate Share'))

);

```



\---



\## 3. Financial Calculation \& Top-Line Splitting Engine



The business architecture dictates that \*\*Producer splits are protected\*\* against corporate adjustments. The calculation protocol applies rules in a strict workflow logic pattern:



1\. \*\*Calculate Base Revenue:\*\* Grab the total `CarrierCommissionAmount` from the base statement line.

2\. \*\*Handle Multi-Producer Cake Splits:\*\* Split the baseline commission among co-producers according to `Policy\_Version\_Producer.ProducerSplitPct` if a policy was co-written.

3\. \*\*Execute Protected Producer Cuts:\*\* Calculate the producer share directly from their `Agreement\_Rule.ProducerSharePct` evaluated against that producer's split pool.

4\. \*\*Distribute Top-Line Overrider:\*\* Calculate Milton Brokerage’s 10% slice off the total top-line pool.

5\. \*\*Branch Absorbs the Balance:\*\* The Branch takes whatever remains (`Total Cut - Producer Cut - Corporate Overrider`).



\### Real-World Math Verification (Python Implementation)

The following verified logic shows how the mathematical engine distributes allocations on a \*\*$1,000 Premium, 12.5% Commission Aviva Auto Policy\*\* written by Kevin at the Canada Branch, under Milton Brokerage (10% Top-line rule):



\* \*\*Gross Policy Premium:\*\* $1,000.00

\* \*\*Total Gross Carrier Commission (12.5%):\*\* $125.00

\* \*\*Kevin's Protected Producer Share (65.0%):\*\* $81.25

\* \*\*Milton Brokerage Corporate Share (10.0%):\*\* $12.50

\* \*\*Canada Branch Net Residual Share:\*\* $31.25



\---



\## 4. Advanced Flexibility: Dynamic Rule Matching \& Chargebacks



\### Handling Mid-Term Cancellations \& Rules Interventions

1\. When a client cancels mid-term, a negative premium modification transaction strikes the `Policy\_Financial\_Ledger` (e.g., Gross Commission = `-$100.00`).

2\. The processing engine fetches the relevant `Agreement\_Rule` entry matching the transaction parameters:

&#x20;  \* \*\*If `AllowChargeback = True`:\*\* The system multiplies the negative commission pool against the producer's share, generating a negative allocation (e.g., `-$65.00`), safely recovering advanced payouts from the agent's next payroll cycle.

&#x20;  \* \*\*If `AllowChargeback = False`:\*\* The engine logs a `$0.00` allocation row for the producer. The entire negative impact passes downstream to be divided among the corporate brokerage and local branch lines according to standard split criteria, preserving varied employment contract styles perfectly.



