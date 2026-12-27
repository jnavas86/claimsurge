metadata description = 'Lets identities read and write the data in Cosmos DB with Microsoft Entra sign-in, without a key.'
param accountName string

@description('Object IDs of the web app identity and of your own account.')
param principalIds array

resource account 'Microsoft.DocumentDB/databaseAccounts@2026-03-15' existing = {
  name: accountName
}

// Built-in data-plane role "Cosmos DB Built-in Data Contributor": read and write items, nothing else.
var dataContributor = '${account.id}/sqlRoleDefinitions/00000000-0000-0000-0000-000000000002'

resource access 'Microsoft.DocumentDB/databaseAccounts/sqlRoleAssignments@2026-03-15' = [
  for principalId in principalIds: {
    parent: account
    name: guid(account.id, principalId, dataContributor)
    properties: {
      roleDefinitionId: dataContributor
      principalId: principalId
      scope: account.id
    }
  }
]
