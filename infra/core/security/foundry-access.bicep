metadata description = 'Gives identities the Foundry User role on the Foundry resource, so they can call models without a key.'
param foundryName string

@description('Objects with id and type (User or ServicePrincipal).')
param principals array

// Built-in role "Foundry User", formerly "Azure AI User".
var foundryUserRoleId = '53ca6127-db72-4b80-b1b0-d745d6d5456d'

resource foundry 'Microsoft.CognitiveServices/accounts@2025-06-01' existing = {
  name: foundryName
}

resource access 'Microsoft.Authorization/roleAssignments@2022-04-01' = [
  for principal in principals: {
    name: guid(foundry.id, principal.id, foundryUserRoleId)
    scope: foundry
    properties: {
      roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', foundryUserRoleId)
      principalId: principal.id
      principalType: principal.type
    }
  }
]
