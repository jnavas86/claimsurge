metadata description = 'A serverless Azure Cosmos DB account without keys: the stand-in claims system and the working store.'
param name string
param location string = resourceGroup().location
param tags object = {}

@description('Set when a network security perimeter protects the account (core/security/network-perimeter.bicep).')
param securedByPerimeter bool = false

// Serverless: no hourly charge, only the reads, writes and storage used.
resource account 'Microsoft.DocumentDB/databaseAccounts@2026-03-15' = {
  name: name
  location: location
  tags: tags
  kind: 'GlobalDocumentDB'
  // Microsoft Learn asks for a managed identity on an account that goes into a perimeter.
  identity: { type: securedByPerimeter ? 'SystemAssigned' : 'None' }
  properties: {
    databaseAccountOfferType: 'Standard'
    capabilities: [{ name: 'EnableServerless' }]
    locations: [{ locationName: location, failoverPriority: 0, isZoneRedundant: false }]
    consistencyPolicy: { defaultConsistencyLevel: 'Session' }
    disableLocalAuth: true
    minimalTlsVersion: 'Tls12'
    publicNetworkAccess: securedByPerimeter ? 'SecuredByPerimeter' : 'Enabled'
  }
}

// The stand-in for the insurer's own claims system. Only app/connector reads or writes it.
resource claimsSystem 'Microsoft.DocumentDB/databaseAccounts/sqlDatabases@2026-03-15' = {
  parent: account
  name: 'insurer-claims'
  properties: { resource: { id: 'insurer-claims' } }
}

// The partition keys match PARTITION_FIELDS in app/connector/claims_system.py.
var claimsContainers = [
  { name: 'policies', partitionKey: '/id' }
  { name: 'claims', partitionKey: '/id' }
  { name: 'decisions', partitionKey: '/claim_id' }
  { name: 'payment-requests', partitionKey: '/claim_id' }
]

resource containers 'Microsoft.DocumentDB/databaseAccounts/sqlDatabases/containers@2026-03-15' = [
  for container in claimsContainers: {
    parent: claimsSystem
    name: container.name
    properties: {
      resource: {
        id: container.name
        partitionKey: { paths: [container.partitionKey], kind: 'Hash' }
      }
    }
  }
]

// ClaimSurge's own working store. Each task adds the containers it needs.
resource workingStore 'Microsoft.DocumentDB/databaseAccounts/sqlDatabases@2026-03-15' = {
  parent: account
  name: 'working-store'
  properties: { resource: { id: 'working-store' } }
}

// The partition key matches PARTITION_FIELDS in app/store/working_store.py.
resource cases 'Microsoft.DocumentDB/databaseAccounts/sqlDatabases/containers@2026-03-15' = {
  parent: workingStore
  name: 'cases'
  properties: {
    resource: {
      id: 'cases'
      partitionKey: { paths: ['/id'], kind: 'Hash' }
    }
  }
}

// Who opened each claim and who was refused, one item each. The partition key matches PARTITION_FIELDS in
// app/store/working_store.py.
resource accessLog 'Microsoft.DocumentDB/databaseAccounts/sqlDatabases/containers@2026-03-15' = {
  parent: workingStore
  name: 'access-log'
  properties: {
    resource: {
      id: 'access-log'
      partitionKey: { paths: ['/case_id'], kind: 'Hash' }
    }
  }
}

// What the results view keeps: each claim's timing and the adjuster's corrections. The partition key matches
// PARTITION_FIELDS in app/store/working_store.py.
resource results 'Microsoft.DocumentDB/databaseAccounts/sqlDatabases/containers@2026-03-15' = {
  parent: workingStore
  name: 'results'
  properties: {
    resource: {
      id: 'results'
      partitionKey: { paths: ['/case_id'], kind: 'Hash' }
    }
  }
}

output name string = account.name
output endpoint string = account.properties.documentEndpoint
