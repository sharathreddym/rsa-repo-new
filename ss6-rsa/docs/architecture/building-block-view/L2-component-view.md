Here's the **L2 Component View** for **Requirement Similarity Assist (RSA)** based on the provided block diagram:

---

# **L2 Component View - Requirement Similarity Assist (RSA)**

## **Overview**  
This document provides a detailed breakdown of the **Level 2 Block Diagram** for the **Requirement Similarity Assist (RSA)** application, outlining its key components, their responsibilities, and interactions.

## **Block Diagram Components**  

### 1. **User Roles**  
- **GB Admin**: Responsible for providing base requirement sets and configuring the use case.  
- **User Flow**: Enables users to upload current requirement sets and select base projects for similarity analysis.  

### 2. **Base Requirements Processing**  
- **Base Requirements Set**: A predefined set of requirements used for comparison.  
- **Context Catalogue**: Stores contextual information associated with the base requirements.  
- **Sys2. Requirements**: Processes system-level requirements for selection.  
- **Project Selection**: Allows users to choose relevant projects.  
- **Use Case Configuration**: Customizes the requirement comparison process based on use case needs.  

### 3. **Requirement Processing & Attribute Selection**  
- **Upload Current Requirements Set**: Users provide a new set of requirements for comparison.  
- **Base Projects Selection**: Users select historical projects that will be used for comparison.  
- **Attribute Selection**: Filters and maps attributes from both the uploaded and historical requirement sets.  

### 4. **Preprocessing Operations**  
- **Modules Selection**: Determines which functional modules are considered for similarity analysis.  
- **Column Selection**: Identifies relevant columns for requirement processing.  
- **Column Renaming**: Ensures consistency in column naming for comparison.  
- **Value Mapping**: Maps requirement attributes to standard formats.  

### 5. **Similarity Analysis**  
- **Vector Comparison**: Utilizes vector-based approaches to compare current and historic requirements.  
- **Top-k Selection**: Retrieves the most relevant historical requirements for similarity assessment.  
- **Golden Sample Few-Shots**: Incorporates predefined examples to improve comparison accuracy.  
- **Contextual Similarity Score**: Generates similarity scores based on contextual meaning.  

### 6. **Output Processing**  
- **Threshold Selection**: Defines similarity score thresholds for classification.  
- **Categorization**: Organizes requirements into predefined categories based on similarity.  
- **Report Generation**: Generates comprehensive reports based on the analysis results.  

## **Conclusion**  
The **Requirement Similarity Assist (RSA) Level 2 Component View** provides a structured approach to analyzing requirements using similarity techniques. It integrates user input, preprocessing, vector-based comparison, and contextual analysis to generate meaningful insights and assist in requirement validation.
