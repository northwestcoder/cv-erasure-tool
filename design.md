Commvault erasure tool

"cv-erasure-tool"


Clone the existing github repository:

https://github.com/northwestcoder/satori-eraser-tool


and upgrade it to a modern web app that can be deployed to any major cloud provider. At first we will only test on CCP cloud, but build infrastructure for Azure and AWS as well.

General topology should be a cloud run instance min of 0 max of 1, with a gcp bucket for back end storage.

Store database connection config as json. Store Dry runs as json, Store reporting of live runs as json. Create a useful directory structure accordingly.

The existing tool is a command line procedure. It uses the Satori API to find instances of information across multiple databases. Sato was acquired by Commvault. You will want to find the new API for the Satori product.

The new general docs are:
https://documentation.commvault.com/v11/software/introduction_to_data_access_manager.html

The latest API is:
https://documentation.commvault.com/v11/software/api_reference.html


The new Web tool should let you search for common Pii information ("COL") such as email, SSN birthdate, address, and first + last name. If a user starts searching in one field, the other fields should be greyed out. It should be a single field search process. e.g. from the original README:

for all discovered HOST.DB.SCHEMA.LOCATION:
	select * from HOST.DB.SCHEMA.LOCATION where COL = 'janedoe@somedomain.com'

For the format and look and feel and CSS for this web app, mimic the existing Commvault documentation CSS. Place the commvault logo in the upper left of this app.


Addition:

Also create a mock server meant to demonstrate all of the functionality. It can emulate a collection of actual data sources as you see fit. Don't overthink this part :)



